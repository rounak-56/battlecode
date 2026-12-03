"""Prove the web API simulates exactly what the local harness simulates.

Run: python3 -m unittest tests.sim_parity -v
"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

WEBAPP = Path(__file__).resolve().parents[1]
REPO = WEBAPP.parent
LAB = REPO / "DEADLOCK_ARENA_LAB" / "arena_lab"

sys.path.insert(0, str(WEBAPP / "api" / "_lib"))
sys.path.insert(0, str(LAB))

import inprocess  # noqa: E402
import registry  # noqa: E402
import sim  # noqa: E402

FIELD = ["v6", "v5_tactical", "bot_starter", "bot_rusher"]
SEED = 9
ARENA = "hollow_manor_default"


class ParityTests(unittest.TestCase):
    def test_replay_matches_inprocess_runner(self):
        result = sim.run_match(SEED, ARENA, FIELD)
        match_id = registry.match_id(SEED, ARENA, FIELD)
        spec = {
            "arena": registry.load_arena(ARENA),
            "agents": [
                (str(registry.fighter_path(fighter_id)), registry.label(fighter_id))
                for fighter_id in FIELD
            ],
            "seed": SEED,
            "match_id": match_id,
            "hero_seat": 0,
        }
        reference = inprocess.play_match(spec)
        self.assertEqual(result["replay"]["match_id"], match_id)
        self.assertEqual(result["replay"]["frames"], reference["replay"]["frames"])
        self.assertEqual(
            result["replay"]["final_state_hash"],
            reference["replay"]["final_state_hash"],
        )


if __name__ == "__main__":
    unittest.main()
