"""POST /api/simulate — run one match with four bundled agents."""
from __future__ import annotations

import json
import sys
import traceback
from http.server import BaseHTTPRequestHandler
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "_lib"))

import registry  # noqa: E402
import sim  # noqa: E402

MAX_BODY = 2048
MAX_RESPONSE = 3_500_000


def _error(code: str, detail: str) -> dict:
    return {"error": {"code": code, "detail": detail}}


def _validate(payload) -> tuple[int, str, list[str]]:
    if not isinstance(payload, dict):
        raise ValueError("body must be a JSON object")
    if set(payload) != {"seed", "arenaId", "seats"}:
        raise ValueError("expected exactly seed, arenaId, seats")

    seed = payload["seed"]
    if type(seed) is not int or not 0 <= seed <= registry.MAX_SEED:
        raise ValueError("seed must be an integer in [0, 2^31-1]")

    arena_id = payload["arenaId"]
    if not isinstance(arena_id, str) or arena_id not in registry.ARENA_IDS:
        raise ValueError("unknown arenaId")

    seats = payload["seats"]
    if not isinstance(seats, list) or len(seats) != 4:
        raise ValueError("seats must be a list of exactly four entries")
    agent_ids = []
    for entry in seats:
        if not isinstance(entry, dict) or set(entry) != {"agentId"}:
            raise ValueError("each seat must be {\"agentId\": ...}")
        agent_id = entry["agentId"]
        if not isinstance(agent_id, str) or agent_id not in registry.FIGHTERS:
            raise ValueError("unknown agentId")
        agent_ids.append(agent_id)
    return seed, arena_id, agent_ids


def _strip_optional(payload: dict) -> None:
    for frame in payload.get("replay", {}).get("frames", []):
        frame.pop("warnings", None)
        frame.pop("drops", None)


class handler(BaseHTTPRequestHandler):
    def _send(self, status: int, body: bytes) -> None:
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        self.wfile.write(body)

    def _json(self, status: int, payload: dict) -> None:
        encoded = json.dumps(payload, separators=(",", ":")).encode("utf-8")
        if len(encoded) > MAX_RESPONSE:
            _strip_optional(payload)
            encoded = json.dumps(payload, separators=(",", ":")).encode("utf-8")
        if len(encoded) > MAX_RESPONSE:
            self._send(500, json.dumps(_error("REPLAY_TOO_LARGE", "replay exceeds response limit"), separators=(",", ":")).encode())
            return
        self._send(status, encoded)

    def do_OPTIONS(self) -> None:  # noqa: N802
        self.send_response(204)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()

    def do_POST(self) -> None:  # noqa: N802
        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            self._json(400, _error("BAD_REQUEST", "invalid Content-Length"))
            return
        if length <= 0 or length > MAX_BODY:
            self._json(413, _error("BAD_REQUEST", "request body size out of range"))
            return

        try:
            payload = json.loads(self.rfile.read(length))
        except (ValueError, UnicodeDecodeError):
            self._json(400, _error("BAD_REQUEST", "body is not valid JSON"))
            return

        try:
            seed, arena_id, agent_ids = _validate(payload)
        except ValueError as exc:
            self._json(400, _error("BAD_REQUEST", str(exc)))
            return

        try:
            result = sim.run_match(seed, arena_id, agent_ids)
        except sim.SimTimeout as exc:
            self._json(504, _error("SIM_TIMEOUT", str(exc)))
            return
        except Exception:
            traceback.print_exc()
            self._json(500, _error("INTERNAL", "simulation failed"))
            return

        self._json(200, result)

    def log_message(self, fmt: str, *args) -> None:  # keep Vercel logs quiet
        pass
