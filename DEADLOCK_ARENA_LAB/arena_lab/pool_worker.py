"""Match execution task shared by the serial and the process-pool tournament front ends.

Why this exists: play_match() returns the whole match -- teams, per-tick trace, event
log, replay frames, hero observation/reply blobs. Keeping that in one process is free, but
pickling it back through a pool pipe is not: a 160-tick replay is a few hundred KB, and
15,000 of them is gigabytes of serialization that would eat the parallel speedup.

So the worker computes what the parent actually needs (diagnostic tags, the compact result
row, the per-agent stats), writes any artifacts this match's replay policy allows, and then
drops the heavy keys before returning. The parent only ever handles the compact result,
which is exactly the shape analyze.write_reports() expects for pre-saved replays.
"""
from __future__ import annotations

import json
import time
from pathlib import Path

from analyze import CRITICAL, diagnose, write_repro, write_trace
from runner import play_match

#: Heavy keys stripped before the result crosses back to the parent process.
BLOB_KEYS = ("replay", "trace", "events", "hero_obs", "hero_reply")


def match_row(result, tags):
    """Compact per-match summary row sent to the browser."""
    sample = result["teams"][result["hero_seat"]]
    return {
        "id": result["match_id"], "arena": result["arena"], "seat": result["hero_seat"],
        "place": sample["place"], "relay_points": sample["relay_points"],
        "alive": sample["alive"], "ticks": result["ticks"],
        "labels": [t["label"] for t in result["teams"]],
        "places": [t["place"] for t in result["teams"]],
        "points": [t["relay_points"] for t in result["teams"]],
        "tags": [list(t) for t in tags],
    }


def arena_index_of(match_id: str, default: int = 0) -> int:
    """`a03_m0042` -> 3. Used when folding resumed rows back into arena progress."""
    text = str(match_id)
    if text.startswith("a") and "_" in text:
        head = text[1:text.index("_")]
        try:
            return int(head)
        except ValueError:
            return default
    return default


def replay_wanted(policy: dict, match_id: str, tags, hero_place: int, had_problems: bool = False) -> bool:
    """Decide whether this match keeps its replay/trace/events files.

    "failed" is the default because it is the mode that actually keeps a 15,000-match run
    affordable: only matches with a protocol fault, a timeout, or a bad hero placement are
    replayable later.
    """
    mode = policy.get("save_replays", "failed")
    if mode == "all":
        return True
    if mode == "none":
        return False
    if mode == "selected":
        return match_id in set(policy.get("replay_ids") or ())
    return any(t[0] in CRITICAL for t in tags) or had_problems or hero_place >= int(policy.get("bad_place", 3))


def write_artifacts(result, tags, out_dir) -> dict:
    """Persist replay / trace / events / repro for one match. Returns stored paths.

    The output subfolders are created once when the job is built, not per match: at
    15,000 matches the repeated mkdir calls were measurable syscalls for nothing.
    """
    out = Path(out_dir)
    match_id = result["match_id"]
    files = {}
    replay_path = out / "replays" / f"{match_id}.json"
    replay_path.write_text(json.dumps(result["replay"], separators=(",", ":")), encoding="utf-8")
    files["replay_path"] = str(replay_path)

    trace_json = {str(t): {str(k): v for k, v in d.items()} for t, d in (result["trace"] or {}).items()}
    trace_path = out / "trace_data" / f"{match_id}.json"
    trace_path.write_text(json.dumps(trace_json, separators=(",", ":")), encoding="utf-8")
    files["trace_path"] = str(trace_path)

    events_path = out / "event_data" / f"{match_id}.json"
    events_path.write_text(json.dumps(result["events"], separators=(",", ":")), encoding="utf-8")
    files["events_path"] = str(events_path)

    write_trace(result, out / "traces" / f"{match_id}.txt")
    write_repro(result, tags, out / "repro")
    return files


def compact(result: dict) -> dict:
    """Drop the blobs that only the worker needed."""
    return {k: v for k, v in result.items() if k not in BLOB_KEYS}


def live_preview(result: dict) -> dict:
    """Replay frames handed to the browser's live viewer after this match finishes.

    In pool mode there is no per-tick channel to the parent, so the live panel shows the
    newest completed match instead of a tick-by-tick feed. The client already stops
    following once `complete` is set, so this costs one blob per watched window.
    """
    replay = result.get("replay") or {}
    return {
        "match_id": result["match_id"], "arena": result["arena"],
        "labels": [t["label"] for t in result["teams"]],
        "map": replay.get("map"), "frames": replay.get("frames", []),
        "events": result.get("events", []), "tick": result["ticks"], "complete": True,
    }


def finalize(spec: dict, result: dict, policy: dict, seconds: float, on_tick_frames=None) -> dict:
    """Tag, store artifacts per policy, and build the parent-side payload."""
    tags = diagnose(result)
    hero_place = result["teams"][result["hero_seat"]]["place"]
    had_problems = any(t["problems"] for t in result["teams"])
    files = {}
    if replay_wanted(policy, result["match_id"], tags, hero_place, had_problems):
        try:
            files = write_artifacts(result, tags, policy["out_dir"])
        except OSError as exc:
            files = {"artifact_error": f"{type(exc).__name__}: {exc}"}
    stored = compact(result)
    payload = {
        "match_id": result["match_id"],
        "arena_index": spec.get("arena_index", arena_index_of(result["match_id"])),
        "seconds": round(seconds, 4),
        "result": stored,
        "tags": tags,
        "row": match_row(stored, tags),
        "files": files,
        "labels": [label for _path, label in spec["agents"]],
        "hero_seat": result["hero_seat"],
        "problems": [t["problems"] for t in stored["teams"]],
        "had_problems": had_problems,
    }
    if policy.get("live"):
        payload["live"] = live_preview(result)
    if on_tick_frames is not None:
        payload["tick_frames"] = on_tick_frames
    return payload


def run_match_task(spec: dict, policy: dict) -> dict:
    """Entry point executed inside a pool worker (module-level so it pickles)."""
    started = time.monotonic()
    result = play_match(spec)
    return finalize(spec, result, policy, time.monotonic() - started)
