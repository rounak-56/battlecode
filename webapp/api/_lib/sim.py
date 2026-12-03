"""Run one Battlecode match for the web API.

Deliberately mirrors the harness's in-process runner so replays stay
byte-identical for the same (seed, arena, field). Differences:

* every seat gets a *fresh module object per request*, so duplicate agents and
  warm serverless instances cannot share `_MEM` globals;
* a wall-clock guard turns a runaway agent into a 504 instead of a platform kill;
* per-seat timings and faults are returned for the UI.
"""
from __future__ import annotations

import importlib.util
import sys
import time
import uuid
from pathlib import Path

LIB = Path(__file__).resolve().parent
for _path in (LIB, LIB / "sdk", LIB / "bots"):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))

import agent_sdk  # noqa: E402
import engine  # noqa: E402
import registry  # noqa: E402
import runner  # noqa: E402

SEATS = 4


class SimTimeout(Exception):
    """The match exceeded the API's wall-clock budget."""


def _load_decide(fighter_id: str, seat: int) -> callable:
    path = registry.fighter_path(fighter_id)
    module_name = f"seat{seat}_{fighter_id}_{uuid.uuid4().hex}"
    spec = importlib.util.spec_from_file_location(module_name, path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot build an import spec for {path.name}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    decide = getattr(module, "decide", None)
    if not callable(decide):
        raise RuntimeError(f"{path.name} does not define decide(state)")
    return decide


def _seat_meta(m: engine.Match, seat: int, fighter_id: str, faults, startup_error, timings) -> dict:
    team = m.teams[seat]
    return {
        "seat": seat,
        "agentId": fighter_id,
        "label": registry.label(fighter_id),
        "relayPoints": team.points,
        "hp": sum(u.hp for u in team.living()),
        "alive": not team.eliminated,
        "elimTick": team.elim_tick,
        "faults": [{"tick": tick, "code": code} for tick, code in faults[seat]],
        "startupError": startup_error[seat],
        "avgMs": round(sum(timings[seat]) / len(timings[seat]), 2) if timings[seat] else None,
        "maxMs": round(max(timings[seat]), 2) if timings[seat] else None,
    }


def run_match(
    seed: int,
    arena_id: str,
    agent_ids: list[str],
    wall_seconds: float = 55.0,
) -> dict:
    if len(agent_ids) != SEATS:
        raise ValueError("exactly four seats are required")

    started = time.monotonic()
    arena_doc = registry.load_arena(arena_id)
    arena = engine.Arena(arena_doc, source=arena_id)
    match_id = registry.match_id(seed, arena_id, agent_ids)
    m = engine.Match(
        arena,
        [registry.label(agent_id) for agent_id in agent_ids],
        seed=seed,
        match_id=match_id,
    )

    deciders: list = []
    startup_error: list[str | None] = [None] * SEATS
    faults: list[list[tuple[int, str]]] = [[] for _ in range(SEATS)]
    timings: list[list[float]] = [[] for _ in range(SEATS)]

    for seat, agent_id in enumerate(agent_ids):
        try:
            deciders.append(_load_decide(agent_id, seat))
        except Exception as exc:  # same outcome as a process that never says READY
            deciders.append(None)
            startup_error[seat] = f"{type(exc).__name__}: {exc}"
            faults[seat].append((0, "IMPORT_FAILED"))

    rng = [(None, None)] * SEATS
    deadline = started + wall_seconds

    for tick in range(1, arena.max_ticks + 1):
        if time.monotonic() > deadline:
            raise SimTimeout(f"match exceeded {wall_seconds:.0f}s")

        m.begin_tick(tick)
        raw: dict = {}
        for seat, team in enumerate(m.teams):
            if team.eliminated or deciders[seat] is None:
                continue

            frame = {
                "match_id": m.match_id,
                "tick": tick,
                "observation": m.observation(seat),
            }
            agent_sdk._agent_rng, agent_sdk._agent_rng_identity = rng[seat]
            began = time.monotonic()
            reply = None
            try:
                state = agent_sdk.Observation.from_wire(frame["observation"])
                reply = {
                    "match_id": m.match_id,
                    "tick": tick,
                    **deciders[seat](state).to_wire(),
                }
            except Exception:
                faults[seat].append((tick, "AGENT_EXCEPTION"))
            finally:
                rng[seat] = (agent_sdk._agent_rng, agent_sdk._agent_rng_identity)
                agent_sdk._agent_rng = agent_sdk._agent_rng_identity = None

            if reply is None:
                continue
            why = runner.check_reply(reply, m.match_id, tick, team)
            if why is not None:
                faults[seat].append((tick, why))
                continue

            timings[seat].append((time.monotonic() - began) * 1000.0)
            raw[seat] = reply

        m.resolve(tick, raw)
        if m.finished:
            break

    groups = m.ranking()
    placement: dict[int, dict] = {}
    for start, team_ids, points in groups:
        for team_id in team_ids:
            placement[team_id] = {
                "place": start + 1,
                "tied": len(team_ids) > 1,
                "tournamentPoints": points,
            }

    seats = []
    for seat, agent_id in enumerate(agent_ids):
        seats.append(
            {
                **_seat_meta(m, seat, agent_id, faults, startup_error, timings),
                **placement[seat],
            }
        )

    events_by_tick: dict[str, list[dict]] = {}
    for event in m.events:
        events_by_tick.setdefault(str(event["tick"]), []).append(event)

    sim_ms = round((time.monotonic() - started) * 1000.0, 1)
    replay = m.replay()

    # Drop module references so warm instances do not pin agent globals.
    deciders.clear()

    return {
        "replay": replay,
        "meta": {
            "matchId": match_id,
            "arenaId": arena_id,
            "arenaName": arena.name,
            "seed": seed,
            "simMs": sim_ms,
            "ticks": len(replay["frames"]),
            "seats": seats,
        },
        "eventsByTick": events_by_tick,
    }
