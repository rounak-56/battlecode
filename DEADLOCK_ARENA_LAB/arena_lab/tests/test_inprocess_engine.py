"""The in-process engine must be the same simulation as the subprocess one, down to the bytes."""
from __future__ import annotations

import json
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

LAB = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(LAB))
sys.path.insert(0, str(LAB / "sdk"))

import inprocess  # noqa: E402
from runner import play_match as play_subprocess, resolve_agent  # noqa: E402

ARENA = json.loads((LAB / "arenas" / "hollow_manor_default.json").read_text(encoding="utf-8"))
_probes = []           # scratch folders holding the fake agent programs, removed after the run


def agent_named(text):
    """Write a throwaway agent program to a unique path (the engine caches imports by path)."""
    folder = tempfile.mkdtemp(prefix="inprocess_probe_")
    path = os.path.join(folder, "probe_%d_%d.py" % (len(_probes), abs(hash(text)) % 9973))
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(text)
    _probes.append(folder)
    return path


def make_spec(match_id, agents, seed, hero_seat=0):
    return dict(arena=ARENA, agents=agents, seed=seed, match_id=match_id, timeout_ms=1000,
                startup_ms=10000, log_dir=tempfile.mkdtemp(), hero_seat=hero_seat)


class InProcessEngineTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.field = [resolve_agent(s) for s in ("starter", "rusher", "turtle", "idle")]

    @classmethod
    def tearDownClass(cls):
        for folder in _probes:
            shutil.rmtree(folder, ignore_errors=True)
        _probes.clear()

    def test_replay_and_events_are_identical(self):
        for seed in (301, 302):
            sid = "ident%d" % seed
            slow = play_subprocess(make_spec(sid, self.field, seed))
            fast = inprocess.play_match(make_spec(sid, self.field, seed))
            self.assertEqual(slow["replay"]["frames"], fast["replay"]["frames"], "replay diverged at seed %d" % seed)
            self.assertEqual(slow["events"], fast["events"], "events diverged at seed %d" % seed)
            self.assertEqual([t["place"] for t in slow["teams"]], [t["place"] for t in fast["teams"]])
            self.assertEqual(slow["ticks"], fast["ticks"])

    def test_result_shape_is_the_same_so_reports_and_repro_still_work(self):
        slow = play_subprocess(make_spec("shape1", self.field, 311))
        fast = inprocess.play_match(make_spec("shape1", self.field, 311))
        self.assertEqual(set(slow), set(fast))
        for a, b in zip(slow["teams"], fast["teams"]):
            self.assertEqual(set(a), set(b))
            self.assertEqual(a["label"], b["label"])
        self.assertTrue(fast["hero_obs"] and fast["hero_reply"], "repro needs the hero's recorded frames")
        self.assertEqual(sorted(fast["hero_obs"]), sorted(fast["hero_reply"]))

    def test_two_seats_of_one_file_is_refused(self):
        one = self.field[0]
        with self.assertRaises(ValueError):
            inprocess.play_match(make_spec("dup1", [one, one, self.field[1], self.field[2]], 321))

    def test_agent_without_decide_is_reported_like_a_process_that_never_readied(self):
        broken = agent_named("x = 1\n")
        field = [(broken, "broken")] + self.field[:3]
        result = inprocess.play_match(make_spec("bad1", field, 331))
        seat = [t for t in result["teams"] if t["label"] == "broken"][0]
        self.assertTrue(seat["startup_failed"])
        self.assertEqual(seat["problems"][0][1], "IMPORT_FAILED")
        self.assertIn("decide", seat["stderr_tail"])

    def test_agent_that_raises_is_flagged_and_acts_on_nothing(self):
        risky = agent_named("def decide(state):\n    raise RuntimeError('boom')\n")
        field = [(risky, "risky")] + self.field[:3]
        result = inprocess.play_match(make_spec("raise1", field, 341, hero_seat=0))
        seat = [t for t in result["teams"] if t["label"] == "risky"][0]
        self.assertFalse(seat["startup_failed"])
        self.assertIn("AGENT_EXCEPTION", {why for _tick, why in seat["problems"]})
        self.assertIn("boom", seat["stderr_tail"])
        self.assertIsNone(seat["avg_ms"], "a seat that never answered has no timing")
        self.assertEqual(seat["stats"].get("protocol_or_timeout_AGENT_EXCEPTION", 0), len(seat["problems"]))
        self.assertGreater(len(seat["problems"]), 0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
