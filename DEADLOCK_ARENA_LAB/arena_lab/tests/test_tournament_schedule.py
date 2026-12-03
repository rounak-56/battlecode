import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
from tournament import build_schedule


class TournamentScheduleTests(unittest.TestCase):
    def setUp(self):
        self.agents = [{"id": f"a{i}"} for i in range(5)]

    def test_exhaustive_is_n_permute_4(self):
        schedule = build_schedule(self.agents, "exhaustive")
        self.assertEqual(len(schedule), 5 * 4 * 3 * 2)
        self.assertEqual(len({tuple(a["id"] for a in row) for row in schedule}), 120)

    def test_rotate_is_four_per_subset(self):
        schedule = build_schedule(self.agents, "rotate")
        self.assertEqual(len(schedule), 4 * 5)
        self.assertEqual(len({frozenset(a["id"] for a in row) for row in schedule}), 5)
        for row in schedule:
            self.assertEqual(len({a["id"] for a in row}), 4)

    def test_unknown_schedule_rejected(self):
        with self.assertRaises(ValueError):
            build_schedule(self.agents, "random")


if __name__ == "__main__":
    unittest.main()
