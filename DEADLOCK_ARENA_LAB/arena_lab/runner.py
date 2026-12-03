"""Runs real agent programs (the same NDJSON protocol the SDK speaks) through an engine.Match."""
from __future__ import annotations

import json
import os
import queue
import subprocess
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from engine import ACTIONS, Arena, Match

LAB = Path(__file__).resolve().parent
SDK_DIR = LAB / "sdk"
BOT_DIR = LAB / "bots"
BUILTIN = {"starter": BOT_DIR / "starter.py", "idle": BOT_DIR / "idle.py", "rusher": BOT_DIR / "rusher.py", "turtle": BOT_DIR / "turtle.py"}
MAX_REPLY = 16 * 1024
MAX_OBS_FRAME = 16 * 1024  # smoke-test frame cap in the kit; real frames are expected to stay inside it


def resolve_agent(spec: str):
    """'starter' -> built-in bot, otherwise a path to a .py file or an executable."""
    if spec in BUILTIN:
        return str(BUILTIN[spec]), spec
    path = Path(spec).expanduser()
    if not path.exists():
        raise FileNotFoundError(f"agent not found: {spec} (built-ins: {', '.join(BUILTIN)})")
    return str(path.resolve()), path.stem


class AgentProc:
    def __init__(self, path: str, log_path: Path):
        cmd = [sys.executable, path] if path.endswith(".py") else [path]
        env = dict(os.environ)
        env["PYTHONPATH"] = str(SDK_DIR) + os.pathsep + env.get("PYTHONPATH", "")
        env["PYTHONUNBUFFERED"] = "1"
        env.pop("DEADLOCK_PROTOCOL_FD", None)
        self.log_path = log_path
        self.log = open(log_path, "wb")
        self.proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=self.log, env=env, cwd=str(Path(path).parent))
        self.lines: queue.Queue = queue.Queue()
        self.dead = False
        threading.Thread(target=self._pump, daemon=True).start()

    def _pump(self):
        try:
            for line in self.proc.stdout:
                self.lines.put(line)
        finally:
            self.lines.put(None)

    def send(self, obj) -> bool:
        if self.dead or self.proc.poll() is not None:
            self.dead = True
            return False
        try:
            self.proc.stdin.write((json.dumps(obj, separators=(",", ":")) + "\n").encode())
            self.proc.stdin.flush()
            return True
        except (BrokenPipeError, OSError):
            self.dead = True
            return False

    def recv(self, match_id, tick, deadline):
        """Return (reply_dict | None, reason). Stale replies from earlier ticks are discarded."""
        while True:
            wait = deadline - time.monotonic()
            if wait <= 0:
                return None, "TIMEOUT"
            try:
                raw = self.lines.get(timeout=wait)
            except queue.Empty:
                return None, "TIMEOUT"
            if raw is None:
                self.dead = True
                return None, "PROCESS_EXITED"
            if len(raw) > MAX_REPLY:
                return None, "REPLY_TOO_LARGE"
            try:
                msg = json.loads(raw)
            except ValueError:
                return None, "MALFORMED_JSON"
            if not isinstance(msg, dict):
                return None, "REPLY_NOT_OBJECT"
            if msg.get("match_id") == match_id and isinstance(msg.get("tick"), int) and msg["tick"] < tick:
                continue  # late answer to an earlier tick
            return msg, None

    def close(self):
        try:
            self.proc.kill()
        except OSError:
            pass
        try:
            self.proc.wait(timeout=2)
        except subprocess.TimeoutExpired:
            pass
        self.log.close()

    def stderr_tail(self, n=1500):
        try:
            return self.log_path.read_bytes()[-n:].decode("utf-8", "replace")
        except OSError:
            return ""


def check_reply(msg, match_id, tick, team):
    """Protocol check: returns an error string or None."""
    if msg.get("match_id") != match_id or msg.get("tick") != tick:
        return "WRONG_MATCH_OR_TICK"
    actions, prio = msg.get("actions", []), msg.get("priority", [])
    if not isinstance(actions, list) or not isinstance(prio, list) or len(actions) > 2 or len(prio) > 2:
        return "BAD_BUNDLE_SHAPE"
    own = {u.id for u in team.units}
    seen = set()
    for a in actions:
        if not isinstance(a, dict) or a.get("action") not in ACTIONS or type(a.get("unit_id")) is not int:
            return "BAD_ACTION_OBJECT"
        if a["unit_id"] not in own:
            return "FOREIGN_UNIT"
        if a["unit_id"] in seen:
            return "DUPLICATE_UNIT_ACTION"
        seen.add(a["unit_id"])
    return None


def play_match(spec: dict, on_tick=None) -> dict:
    """Run one 4-agent match. ``spec`` keys: arena (dict), agents [(path,label)]*4 in seat order, seed, match_id,
    timeout_ms, startup_ms, log_dir, hero_seat."""
    arena = Arena(spec["arena"], source=spec["arena"].get("name", "arena"))
    labels = [a[1] for a in spec["agents"]]
    m = Match(arena, labels, seed=spec["seed"], match_id=spec["match_id"])
    log_dir = Path(spec["log_dir"])
    log_dir.mkdir(parents=True, exist_ok=True)
    procs, startup_failed = [], [False] * 4
    for seat, (path, label) in enumerate(spec["agents"]):
        procs.append(AgentProc(path, log_dir / f"{spec['match_id']}_seat{seat}_{label}.log"))
    problems = [[] for _ in range(4)]          # (tick, reason)
    timing = [[] for _ in range(4)]
    hero = spec.get("hero_seat")
    hero_obs, hero_reply = {}, {}
    max_frame = 0
    try:
        t0 = time.monotonic()
        for seat, p in enumerate(procs):
            p.send({"match_id": m.match_id, "tick": 0, "observation": {"warmup": True}})
        # Read all READY responses concurrently. Sequential recv() calls can
        # consume another agent's shared startup budget and create false timeouts.
        startup_deadline = t0 + spec["startup_ms"] / 1000
        with ThreadPoolExecutor(max_workers=4) as readers:
            futures = {seat: readers.submit(p.recv, m.match_id, 0, startup_deadline)
                       for seat, p in enumerate(procs)}
            for seat, future in futures.items():
                msg, why = future.result()
                if why or not isinstance(msg, dict) or msg.get("status") != "READY":
                    startup_failed[seat] = True
                    problems[seat].append((0, why or "NO_READY"))
        for t in range(1, arena.max_ticks + 1):
            m.begin_tick(t)
            sent = {}
            for seat, p in enumerate(procs):
                tm = m.teams[seat]
                if tm.eliminated or startup_failed[seat] or p.dead:
                    continue
                obs = m.observation(seat)
                frame = {"match_id": m.match_id, "tick": t, "observation": obs}
                if seat == hero:
                    hero_obs[t] = frame
                size = len(json.dumps(frame, separators=(",", ":")))
                max_frame = max(max_frame, size)
                if size > MAX_OBS_FRAME and not tm.stats["oversize_frame_noted"]:
                    tm.stats["oversize_frame_noted"] += 1
                if p.send(frame):
                    sent[seat] = time.monotonic()
            raw = {}
            # Collect replies concurrently: each agent gets its own deadline
            # measured from its send time, independent of seat ordering.
            with ThreadPoolExecutor(max_workers=max(1, len(sent))) as readers:
                futures = {seat: readers.submit(procs[seat].recv, m.match_id, t,
                          started + spec["timeout_ms"] / 1000)
                          for seat, started in sent.items()}
                for seat, future in futures.items():
                    msg, why = future.result()
                    elapsed = (time.monotonic() - sent[seat]) * 1000
                    if why is None:
                        why = check_reply(msg, m.match_id, t, m.teams[seat])
                    if why is None:
                        timing[seat].append(elapsed)
                        raw[seat] = msg
                        if seat == hero:
                            hero_reply[t] = msg
                    else:
                        problems[seat].append((t, why))
                        m.teams[seat].stats["protocol_or_timeout_" + why] += 1
            m.resolve(t, raw)
            if on_tick is not None:
                try:
                    replay_map = {"width": 20, "height": 20,
                                  "walls": [{"x": x, "y": y} for x, y in sorted(arena.walls)],
                                  "wells": [{"id": w["id"], "position": {"x": w["pos"][0], "y": w["pos"][1]}} for w in m.wells],
                                  "relays": [{"id": r["id"], "position": {"x": r["pos"][0], "y": r["pos"][1]}} for r in m.relays]}
                    keep_running = on_tick({"match_id": m.match_id, "tick": t, "frame": m.frames[-1], "map": replay_map, "events": list(m.events)})
                    if keep_running is False:
                        break
                except Exception:
                    # UI streaming must never break an otherwise valid match.
                    pass
            if m.finished:
                break
    finally:
        tails = [p.stderr_tail() for p in procs]
        exit_codes = [p.proc.poll() for p in procs]
        for p in procs:
            p.close()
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
            "hp": sum(u.hp for u in tm.living()), "alive": not tm.eliminated, "elim_tick": tm.elim_tick, "player_deaths": tm.player_deaths,
            "stats": dict(tm.stats), "problems": problems[tm.id], "startup_failed": startup_failed[tm.id],
            "avg_ms": sum(ms) / len(ms) if ms else None, "max_ms": max(ms) if ms else None, "stderr_tail": tails[tm.id] if (problems[tm.id] or "Error" in tails[tm.id]) else "",
            "exit_code": exit_codes[tm.id],
        })
    return {"match_id": m.match_id, "seed": spec["seed"], "arena": arena.name, "hero_seat": hero, "ticks": m.t, "teams": teams,
            "events": m.events, "trace": m.trace, "replay": m.replay(), "hero_obs": hero_obs, "hero_reply": hero_reply, "max_frame_bytes": max_frame}
