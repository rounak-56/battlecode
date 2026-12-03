"""In-process match runner: the same simulation and the same result shape, without agent subprocesses.

A hero sweep spends most of its CPU inside the agents' own ``decide()``; the NDJSON pipes are
only ~15%. But ``runner.play_match`` needs four interpreters per match, so eight parallel
matches want 32 processes on an eight-core machine and the extra workers stop paying for
themselves. Calling ``decide()`` directly lets one worker carry a whole match, and ``--jobs``
then scales with the cores you actually have. Replays are byte-identical to the subprocess
runner for the same spec, because these are the same SDK objects the agent process would have
built from the same wire dict.

Not for untrusted code: there is no ``timeout_ms`` and no kill here. An agent that loops forever
hangs its worker, and the per-worker module cache means an agent that keeps per-match state in
module globals must reset it itself (every agent in the kit does, by match identity). Run the
pre-competition check in subprocess mode, which is what the real host does.
"""
from __future__ import annotations

import importlib.util
import json
import os
import sys
import time
from pathlib import Path

from engine import Arena, Match
from runner import MAX_OBS_FRAME, check_reply

SDK_DIR = str(Path(__file__).resolve().parent / "sdk")
if SDK_DIR not in sys.path:
    sys.path.insert(0, SDK_DIR)
import agent_sdk  # noqa: E402

_deciders: dict = {}


def load_decide(path):
    """Import an agent program once per worker and return its ``decide(state)``."""
    key = str(path)
    if key not in _deciders:
        folder = os.path.dirname(key)
        if folder and folder not in sys.path:
            sys.path.insert(0, folder)      # bots/turtle.py does `from rusher import ...`
        module_name = "inprocess_agent_%s_%d" % (Path(key).stem, len(_deciders))
        spec = importlib.util.spec_from_file_location(module_name, key)
        if spec is None or spec.loader is None:
            raise RuntimeError("cannot build an import spec for %s" % key)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        decide = getattr(module, "decide", None)
        if not callable(decide):
            raise RuntimeError("%s does not define decide(state)" % key)
        _deciders[key] = decide
    return _deciders[key]


def play_match(spec: dict, on_tick=None) -> dict:
    """Drop-in replacement for runner.play_match(): same spec keys, same returned dict."""
    agents = spec["agents"]
    paths = [a[0] for a in agents]
    if len(set(paths)) != len(paths):
        raise ValueError("in-process mode needs a distinct file per seat: two seats of the same "
                         "agent would share one module and its per-match globals "
                         "(drop --engine inprocess, or vary the field)")
    arena = Arena(spec["arena"], source=spec["arena"].get("name", "arena"))
    m = Match(arena, [a[1] for a in agents], seed=spec["seed"], match_id=spec["match_id"])
    hero = spec.get("hero_seat")

    problems = [[] for _ in range(4)]
    timing = [[] for _ in range(4)]
    startup_failed = [False] * 4
    errors = [""] * 4
    deciders = []
    for seat, (path, _label) in enumerate(agents):
        try:
            deciders.append(load_decide(path))
        except Exception as exc:                      # the equivalent of a process that never says READY
            deciders.append(None)
            startup_failed[seat] = True
            problems[seat].append((0, "IMPORT_FAILED"))
            errors[seat] = "%s: %s" % (type(exc).__name__, exc)

    hero_obs, hero_reply = {}, {}
    max_frame = 0
    sdk_rng = [(None, None)] * 4                      # SDK seeds one rng per match+seat
    empty = {"actions": [], "priority": []}
    for t in range(1, arena.max_ticks + 1):
        m.begin_tick(t)
        raw = {}
        for seat, tm in enumerate(m.teams):
            if tm.eliminated or startup_failed[seat]:
                continue
            frame = {"match_id": m.match_id, "tick": t, "observation": m.observation(seat)}
            size = len(json.dumps(frame, separators=(",", ":")))
            max_frame = max(max_frame, size)
            if size > MAX_OBS_FRAME and not tm.stats["oversize_frame_noted"]:
                tm.stats["oversize_frame_noted"] += 1
            if seat == hero:
                hero_obs[t] = frame
            agent_sdk._agent_rng, agent_sdk._agent_rng_identity = sdk_rng[seat]
            began = time.monotonic()
            reply, why = None, None
            try:
                state = agent_sdk.Observation.from_wire(frame["observation"])
                reply = {"match_id": m.match_id, "tick": t, **deciders[seat](state).to_wire()}
            except Exception as exc:
                why = "AGENT_EXCEPTION"
                if not errors[seat]:
                    errors[seat] = "%s: %s" % (type(exc).__name__, exc)
            finally:
                sdk_rng[seat] = (agent_sdk._agent_rng, agent_sdk._agent_rng_identity)
                agent_sdk._agent_rng = agent_sdk._agent_rng_identity = None
            if why is None:
                why = check_reply(reply, m.match_id, t, tm)
            if why is not None:                       # a faulting seat acts on nothing, as a timed-out process would
                problems[seat].append((t, why))
                tm.stats["protocol_or_timeout_" + why] += 1
                continue
            timing[seat].append((time.monotonic() - began) * 1000)
            raw[seat] = reply
            if seat == hero:
                hero_reply[t] = reply
        m.resolve(t, raw)
        if on_tick is not None:
            try:
                replay_map = {"width": 20, "height": 20,
                              "walls": [{"x": x, "y": y} for x, y in sorted(arena.walls)],
                              "wells": [{"id": w["id"], "position": {"x": w["pos"][0], "y": w["pos"][1]}} for w in m.wells],
                              "relays": [{"id": r["id"], "position": {"x": r["pos"][0], "y": r["pos"][1]}} for r in m.relays]}
                if on_tick({"match_id": m.match_id, "tick": t, "frame": m.frames[-1], "map": replay_map,
                            "events": list(m.events)}) is False:
                    break
            except Exception:
                pass                                  # UI streaming must never break a valid match
        if m.finished:
            break

    groups = m.ranking()
    place = {}
    for start, ids, pts in groups:
        for tid in ids:
            place[tid] = {"place": start + 1, "tournament_points": pts, "tied": len(ids) > 1}
    teams = []
    for tm in m.teams:
        ms = timing[tm.id]
        teams.append({
            "seat": tm.id, "label": tm.name, **place[tm.id], "relay_points": tm.points,
            "hp": sum(u.hp for u in tm.living()), "alive": not tm.eliminated, "elim_tick": tm.elim_tick,
            "player_deaths": tm.player_deaths, "stats": dict(tm.stats), "problems": problems[tm.id],
            "startup_failed": startup_failed[tm.id], "avg_ms": sum(ms) / len(ms) if ms else None,
            "max_ms": max(ms) if ms else None,
            "stderr_tail": errors[tm.id] if (problems[tm.id] or errors[tm.id]) else "",
            "exit_code": None,                        # no process existed; kept for result-shape parity
        })
    return {"match_id": m.match_id, "seed": spec["seed"], "arena": arena.name, "hero_seat": hero,
            "ticks": m.t, "teams": teams, "events": m.events, "trace": m.trace, "replay": m.replay(),
            "hero_obs": hero_obs, "hero_reply": hero_reply, "max_frame_bytes": max_frame}
