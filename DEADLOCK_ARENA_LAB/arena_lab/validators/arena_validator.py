"""Arena JSON validation.

engine.Arena is the source of truth for what a legal arena is -- it raises ArenaError with
a precise message, so this module adds the checks the engine does not do (file shape,
size, duplicate names, whether the map is actually playable by four teams) and then hands
the document to Arena() for the real schema rules.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

_ARENA_LAB = Path(__file__).resolve().parent.parent
if str(_ARENA_LAB) not in sys.path:
    sys.path.insert(0, str(_ARENA_LAB))

from engine import Arena, ArenaError  # noqa: E402

MAX_ARENA_BYTES = 256 * 1024
TEAMS = 4
UNIT_KINDS = ("STRIDER", "BULWARK")


def _result(name: str, path: str = "") -> dict:
    return {"name": name, "path": path, "ok": True, "errors": [], "warnings": [], "info": {}}


def _summary(arena: Arena, data: dict) -> dict:
    return {
        "arena_name": arena.name,
        "max_ticks": arena.max_ticks,
        "walls": len(arena.walls),
        "relays": len(arena.relays),
        "wells": len(arena.wells),
        "warden_configured": bool(arena.warden_cfg),
        "format_version": str(data.get("format_version", "unset")),
    }


def validate_text(name: str, text: str, path: str = "") -> dict:
    rep = _result(name, path)
    raw = text.encode("utf-8") if isinstance(text, str) else bytes(text or b"")
    rep["info"]["bytes"] = len(raw)
    if len(raw) > MAX_ARENA_BYTES:
        rep["ok"] = False
        rep["errors"].append(f"arena is {len(raw):,} bytes, over the {MAX_ARENA_BYTES:,} byte limit")
        return rep
    try:
        data = json.loads(raw.decode("utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        rep["ok"] = False
        rep["errors"].append(f"not valid JSON: {type(exc).__name__}: {exc}")
        return rep
    if not isinstance(data, dict):
        rep["ok"] = False
        rep["errors"].append(f"top level must be an object, found {type(data).__name__}")
        return rep

    if not any(k in data for k in ("grid", "terrain", "walls", "spawns")):
        rep["ok"] = False
        rep["errors"].append("no map content: expected one of 'grid', 'terrain', 'walls'/'spawns'")
        return rep
    if "name" not in data:
        rep["warnings"].append(f"no 'name' key; the file stem {Path(name).stem!r} will be used")
    grid = data.get("grid", data.get("terrain"))
    if isinstance(grid, list) and any(not isinstance(r, str) for r in grid):
        rep["ok"] = False
        rep["errors"].append("grid/terrain rows must be strings")
        return rep

    try:
        arena = Arena(data, source=name)
    except ArenaError as exc:
        rep["ok"] = False
        rep["errors"].append(str(exc))
        return rep
    except (KeyError, TypeError, ValueError) as exc:
        rep["ok"] = False
        rep["errors"].append(f"engine rejected this arena: {type(exc).__name__}: {exc}")
        return rep

    rep["info"].update(_summary(arena, data))

    for team in range(TEAMS):
        spawns = arena.spawns.get(team, {})
        missing = [k for k in UNIT_KINDS if k not in spawns]
        if missing:
            rep["ok"] = False
            rep["errors"].append(f"team {team} has no {'/'.join(missing)} spawn tile")
    if rep["ok"] and not arena.relays:
        rep["ok"] = False
        rep["errors"].append("arena has no relays: nothing can be captured, so no team can score")
    if rep["ok"] and not arena.wells:
        rep["warnings"].append("arena has no flux wells: teams will run dry fast")
    if rep["ok"]:
        contested = [p for p in arena.relays if p in arena.walls]
        if contested:
            rep["ok"] = False
            rep["errors"].append(f"relay(s) on wall tiles: {contested[:3]}")
    return rep


def validate_file(path) -> dict:
    p = Path(path)
    if not p.is_file():
        rep = _result(p.name, str(p))
        rep["ok"] = False
        rep["errors"].append("file not found")
        return rep
    try:
        text = p.read_text(encoding="utf-8", errors="replace")
    except OSError as exc:
        rep = _result(p.name, str(p))
        rep["ok"] = False
        rep["errors"].append(f"unreadable: {exc}")
        return rep
    return validate_text(p.name, text, str(p))


def validate_dir(folder) -> list:
    return [validate_file(fp) for fp in sorted(Path(folder).glob("*.json"))]


def check_folder(folder) -> dict:
    """Validate a folder of arenas and flag duplicate arena names (they confuse the UI)."""
    reps = validate_dir(folder)
    by_name: dict = {}
    for rep in reps:
        if rep["ok"]:
            by_name.setdefault(rep["info"]["arena_name"], []).append(rep["name"])
    duplicates = {k: v for k, v in by_name.items() if len(v) > 1}
    return {"reports": reps,
            "valid": [r["name"] for r in reps if r["ok"]],
            "invalid": [r["name"] for r in reps if not r["ok"]],
            "duplicate_names": duplicates,
            "ok": all(r["ok"] for r in reps) and bool(reps)}


if __name__ == "__main__":
    import sys as _sys
    targets = _sys.argv[1:]
    out = [validate_file(t) for t in targets] if targets else [check_folder(_ARENA_LAB / "arenas")]
    print(json.dumps(out, indent=1))
