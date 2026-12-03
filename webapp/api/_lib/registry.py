"""Allowlist of fighters and arenas, plus deterministic match identity.

Only ids travel over the wire. A future language-agnostic backend can keep the
same ids and swap where the source lives.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

LIB = Path(__file__).resolve().parent
AGENT_DIR = LIB / "agents"
BOT_DIR = LIB / "bots"
ARENA_DIR = LIB / "arenas"

FIGHTERS: dict[str, dict] = {
    "v2": {
        "label": "Ash Vanguard",
        "sigil": "II",
        "tagline": "First formation. Two units, one plan.",
        "family": "agent",
        "path": AGENT_DIR / "agentV2.py",
    },
    "v3": {
        "label": "Cinder Echo",
        "sigil": "III",
        "tagline": "A quieter copy of the first.",
        "family": "agent",
        "path": AGENT_DIR / "agentV3.py",
    },
    "v4": {
        "label": "Wallwright",
        "sigil": "IV",
        "tagline": "Reads the walls before the enemy.",
        "family": "agent",
        "path": AGENT_DIR / "agentV4.py",
    },
    "v5": {
        "label": "Flux Hunter",
        "sigil": "V",
        "tagline": "Spends flux like it is blood.",
        "family": "agent",
        "path": AGENT_DIR / "agentV5.py",
    },
    "v5_tactical": {
        "label": "Duelist",
        "sigil": "VT",
        "tagline": "Cached fields, sharpened edges.",
        "family": "agent",
        "path": AGENT_DIR / "agentV5_tactical.py",
    },
    "v5_5": {
        "label": "Bloodmoon",
        "sigil": "V5",
        "tagline": "Pressure with a retreat clause.",
        "family": "agent",
        "path": AGENT_DIR / "agentV5_5.py",
    },
    "v6": {
        "label": "Driftbreaker",
        "sigil": "VI",
        "tagline": "Breaks the loop it made itself.",
        "family": "agent",
        "path": AGENT_DIR / "agentV6.py",
    },
    "v9": {
        "label": "Grim Ledger",
        "sigil": "IX",
        "tagline": "Graded risk, scarce flux, no waste.",
        "family": "agent",
        "path": AGENT_DIR / "agentV9.py",
    },
    "v10_hybrid_neural": {
        "label": "Hex Engine",
        "sigil": "X",
        "tagline": "A fledgling neural scorer.",
        "family": "agent",
        "path": AGENT_DIR / "agentV10_hybrid_neural.py",
    },
    "v11_generalist": {
        "label": "Generalist",
        "sigil": "XI",
        "tagline": "One policy for every manor.",
        "family": "agent",
        "path": AGENT_DIR / "agentV11_generalist.py",
    },
    "v12_universal": {
        "label": "Universal",
        "sigil": "XII",
        "tagline": "No fixed routes, no arena names.",
        "family": "agent",
        "path": AGENT_DIR / "agentV12_universal.py",
    },
    "vdeepseek": {
        "label": "Deep Warden",
        "sigil": "D",
        "tagline": "The long reasoning line.",
        "family": "agent",
        "path": AGENT_DIR / "agentVdeepseek.py",
    },
    "vdeepseek_v2": {
        "label": "Deep Warden II",
        "sigil": "D2",
        "tagline": "The second pass.",
        "family": "agent",
        "path": AGENT_DIR / "agentVdeepseek_v2.py",
    },
    "x": {
        "label": "Relay Baron",
        "sigil": "A",
        "tagline": "Owns the relays, denies yours.",
        "family": "agent",
        "path": AGENT_DIR / "agentX.py",
    },
    "xv2": {
        "label": "Relay Baron II",
        "sigil": "A2",
        "tagline": "Every trick, plus safeguards.",
        "family": "agent",
        "path": AGENT_DIR / "agentXv2.py",
    },
    "bot_idle": {
        "label": "The Idle",
        "sigil": "-",
        "tagline": "A training dummy with opinions.",
        "family": "bot",
        "path": BOT_DIR / "idle.py",
    },
    "bot_rusher": {
        "label": "The Rusher",
        "sigil": ">>",
        "tagline": "Straight at the nearest enemy.",
        "family": "bot",
        "path": BOT_DIR / "rusher.py",
    },
    "bot_turtle": {
        "label": "The Turtle",
        "sigil": "[]",
        "tagline": "Camps a relay until the end.",
        "family": "bot",
        "path": BOT_DIR / "turtle.py",
    },
    "bot_starter": {
        "label": "Starter",
        "sigil": "S",
        "tagline": "The kit baseline.",
        "family": "bot",
        "path": BOT_DIR / "starter.py",
    },
}

FIGHTER_IDS = tuple(FIGHTERS)
ARENA_IDS = tuple(sorted(p.stem for p in ARENA_DIR.glob("*.json")))

MAX_SEED = 2**31 - 1


def label(fighter_id: str) -> str:
    return FIGHTERS[fighter_id]["label"]


def load_arena(arena_id: str) -> dict:
    if arena_id not in ARENA_IDS:
        raise ValueError("unknown arena")
    return json.loads((ARENA_DIR / f"{arena_id}.json").read_text(encoding="utf-8"))


def fighter_path(fighter_id: str) -> Path:
    if fighter_id not in FIGHTERS:
        raise ValueError("unknown fighter")
    path = FIGHTERS[fighter_id]["path"]
    if not path.is_file():
        raise FileNotFoundError(f"fighter source missing: {path.name}")
    return path


def match_id(seed: int, arena_id: str, agent_ids: list[str]) -> str:
    """Pure function of the request so equal inputs reproduce equal replays."""
    material = f"{seed}|{arena_id}|{','.join(agent_ids)}".encode("utf-8")
    return "bc-" + hashlib.sha256(material).hexdigest()[:16]
