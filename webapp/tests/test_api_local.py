"""Local checks for the simulation wrapper and the HTTP contract.

Run: python3 -m unittest tests.test_api_local -v
"""
from __future__ import annotations

import json
import sys
import threading
import unittest
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

WEBAPP = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(WEBAPP / "api" / "_lib"))
sys.path.insert(0, str(WEBAPP / "api"))
sys.path.insert(0, str(WEBAPP / "scripts"))

import registry  # noqa: E402
import sim  # noqa: E402
import simulate  # noqa: E402


def _post(port: int, payload) -> tuple[int, dict]:
    data = json.dumps(payload).encode()
    req = urllib.request.Request(
        f"http://127.0.0.1:{port}/api/simulate",
        data=data,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            return resp.status, json.loads(resp.read())
    except urllib.error.HTTPError as exc:
        return exc.code, json.loads(exc.read())


class ValidationTests(unittest.TestCase):
    def test_accepts_known_fighters_and_arena(self):
        seed, arena, seats = simulate._validate(
            {
                "seed": 3,
                "arenaId": "hollow_manor_default",
                "seats": [{"agentId": "bot_starter"}] * 4,
            }
        )
        self.assertEqual((seed, arena), (3, "hollow_manor_default"))
        self.assertEqual(seats, ["bot_starter"] * 4)

    def test_rejects_bad_payloads(self):
        good = {
            "seed": 3,
            "arenaId": "hollow_manor_default",
            "seats": [{"agentId": "bot_starter"}] * 4,
        }
        cases = [
            {**good, "seed": -1},
            {**good, "seed": True},
            {**good, "seed": 2**31},
            {**good, "arenaId": "nope"},
            {**good, "seats": good["seats"][:3]},
            {**good, "seats": [{"agentId": "missing"}] * 4},
            {**good, "extra": 1},
        ]
        for payload in cases:
            with self.subTest(payload=payload):
                with self.assertRaises(ValueError):
                    simulate._validate(payload)


class SimTests(unittest.TestCase):
    FIELD = ["bot_starter", "bot_rusher", "bot_turtle", "bot_idle"]

    def test_replay_shape_and_events(self):
        result = sim.run_match(5, "hollow_manor_default", self.FIELD)
        replay = result["replay"]
        self.assertEqual(replay["schema_version"], 8)
        self.assertGreater(len(replay["frames"]), 10)
        self.assertEqual(result["meta"]["ticks"], len(replay["frames"]))
        ticks = {int(key) for key in result["eventsByTick"]}
        frame_ticks = {frame["tick"] for frame in replay["frames"]}
        self.assertTrue(ticks <= frame_ticks)
        for events in result["eventsByTick"].values():
            for event in events:
                self.assertIn("type", event)
        body = json.dumps(result, separators=(",", ":")).encode()
        self.assertLess(len(body), 3_500_000)
        self.assertEqual(len(result["meta"]["seats"]), 4)
        self.assertTrue(all(seat["startupError"] is None for seat in result["meta"]["seats"]))

    def test_deterministic_and_duplicates_allowed(self):
        field = ["bot_starter", "bot_starter", "bot_rusher", "bot_turtle"]
        first = sim.run_match(11, "hollow_manor_default", field)
        second = sim.run_match(11, "hollow_manor_default", field)
        self.assertEqual(first["replay"]["final_state_hash"], second["replay"]["final_state_hash"])
        self.assertEqual(first["replay"]["frames"], second["replay"]["frames"])
        self.assertEqual(first["meta"]["matchId"], registry.match_id(11, "hollow_manor_default", field))
        for seat in first["meta"]["seats"]:
            self.assertEqual(seat["faults"], [])

    def test_timeout_guard_fires(self):
        with self.assertRaises(sim.SimTimeout):
            sim.run_match(1, "hollow_manor_default", self.FIELD, wall_seconds=0.0)


class HttpTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import dev_api

        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), dev_api.DevRouter)
        cls.port = cls.server.server_address[1]
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join(timeout=2)

    def test_health(self):
        with urllib.request.urlopen(f"http://127.0.0.1:{self.port}/api/health", timeout=10) as resp:
            self.assertEqual(resp.status, 200)
            self.assertTrue(json.loads(resp.read())["ok"])

    def test_simulate_round_trip(self):
        status, body = _post(
            self.port,
            {
                "seed": 4,
                "arenaId": "hollow_manor_default",
                "seats": [{"agentId": "bot_starter"}, {"agentId": "bot_idle"},
                          {"agentId": "bot_rusher"}, {"agentId": "bot_turtle"}],
            },
        )
        self.assertEqual(status, 200)
        self.assertEqual(body["replay"]["schema_version"], 8)

    def test_bad_request(self):
        status, body = _post(self.port, {"seed": -1, "arenaId": "nope", "seats": []})
        self.assertEqual(status, 400)
        self.assertEqual(body["error"]["code"], "BAD_REQUEST")


if __name__ == "__main__":
    unittest.main()
