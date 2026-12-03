#!/usr/bin/env python3
"""Check an agent's local DEADLOCK line protocol on public synthetic frames.

This runs the supplied command as the current user. It is a protocol smoke
test only: it does not sandbox code, simulate the game, predict scores, or
reproduce the official judge.
"""
import json
import importlib.util
from pathlib import Path
import subprocess
import sys

MATCH_ID = "deadlock-public-smoke-test"
MAX_SOURCE_FRAME_BYTES = 16 * 1024
MAX_REPLY_BYTES = 16 * 1024
ALLOWED_ACTIONS = {
    "MOVE", "ATTACK", "DEFEND", "HARVEST", "CAPTURE", "SCAN", "WAIT",
}


def unit(unit_id, kind, x, y, team_id=1, immune=False):
    return {
        "id": unit_id,
        "team_id": team_id,
        "kind": kind,
        "x": x,
        "y": y,
        "hp": 6 if kind == "STRIDER" else 10,
        "immune": immune,
    }


def observation(tick, flux=2, units=None, enemies=None, wells=None, relays=None):
    own_units = (
        [unit(11, "STRIDER", 4, 5), unit(12, "BULWARK", 5, 5)]
        if units is None
        else units
    )
    return {
        "match_id": MATCH_ID,
        "tick": tick,
        "team": {"id": 1, "flux": flux, "units": own_units},
        "visible_enemies": enemies or [],
        "terrain": [],
        "wells": wells or [],
        "relays": relays or [],
        "warden_telegraphs": [],
        "phase_four": None,
    }


def frames():
    requests = [
        {"match_id": MATCH_ID, "tick": 0, "observation": {"warmup": True}},
        {"match_id": MATCH_ID, "tick": 1, "observation": observation(1)},
        {
            "match_id": MATCH_ID,
            "tick": 2,
            "observation": observation(
                2,
                enemies=[unit(21, "STRIDER", 5, 6, team_id=2)],
                wells=[{
                    "id": 0,
                    "position": {"x": 4, "y": 5},
                    "charged": True,
                    "available_from_tick": None,
                }],
            ),
        },
        {
            "match_id": MATCH_ID,
            "tick": 3,
            "observation": observation(
                3,
                flux=1,
                relays=[{
                    "id": 0,
                    "x": 4,
                    "y": 4,
                    "owner_team_id": None,
                    "contested": False,
                    "corrupted": False,
                    "uncontested_owner_ticks": 0,
                }],
            ),
        },
        {"match_id": MATCH_ID, "tick": 4, "observation": observation(4, units=[])},
        {
            "match_id": MATCH_ID,
            "tick": 5,
            "observation": observation(
                5,
                units=[unit(11, "STRIDER", 4, 5, immune=True)],
                enemies=[unit(21, "STRIDER", 5, 5, team_id=2)],
            ),
        },
    ]
    for request in requests:
        encoded = json.dumps(request, separators=(",", ":")).encode("utf-8")
        if len(encoded) > MAX_SOURCE_FRAME_BYTES:
            raise RuntimeError("built-in synthetic frame exceeded its protocol cap")
    return requests


_spec = importlib.util.spec_from_file_location("practice_protocol", Path(__file__).with_name("practice-scenarios.py"))
_protocol = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_protocol)


def validate_reply(reply, request, index):
    _protocol._validate_protocol_response(reply, request)


def main():
    command = sys.argv[1:]
    if not command or command in (["-h"], ["--help"]):
        print("Usage: python3.12 tools/smoke-test.py <agent command>\nSix public protocol frames; not a game simulator or strategy test.")
        return 0 if command else 2
    requests = frames()
    try:
        diagnostic = {}
        replies, timings, sizes = _protocol._execute(command, requests, diagnostics=diagnostic)
        for index,(reply,request) in enumerate(zip(replies,requests)):
            validate_reply(reply,request,index)
        if diagnostic["total_bytes"]:
            print(f"Diagnostics: retained {len(diagnostic['retained'])} of {diagnostic['total_bytes']} bytes; truncated={diagnostic['truncated']}",file=sys.stderr)
            print(diagnostic["retained"][:4096].decode("utf-8",errors="replace"),file=sys.stderr)
    except (OSError,ValueError,subprocess.TimeoutExpired) as error:
        print(f"Protocol/process check failed: {error}",file=sys.stderr)
        return 1
    print("PASS: six synthetic frames, READY handshake, correlated ticks and bounded protocol replies.")
    print("No strategy or full gameplay checks; no score prediction or judge certification.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
