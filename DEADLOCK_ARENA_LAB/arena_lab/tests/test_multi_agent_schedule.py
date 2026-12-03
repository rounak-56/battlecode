import collections
import itertools
import unittest
from pathlib import Path
from pool_worker import arena_index_of
from schedules import build_exhaustive_specs, build_hero_specs
from server import _build_agent_labels
from utils.config import RunConfig

class ExhaustiveCombinationScheduleTests(unittest.TestCase):
    def make_agents(self, count):
        dummy = str(Path(__file__).parents[1] / "bots" / "starter.py")
        return [(dummy, f"agent_{i:02d}") for i in range(count)]

    def make_arenas(self, count):
        return [{"name": f"arena_{i+1}"} for i in range(count)]

    def test_ten_agents_two_arenas_produce_420_matches(self):
        agents = self.make_agents(10)
        arenas = self.make_arenas(2)
        specs, batches = build_exhaustive_specs(agents, arenas, 17, "/tmp/deadlock-test", 1000, 5000)
        self.assertEqual(len(specs), 420)
        self.assertEqual([len(x) for x in batches], [210, 210])
        for batch in batches:
            combos = [frozenset(label for _, label in spec["agents"]) for spec in batch]
            self.assertEqual(len(set(combos)), 210)
            self.assertEqual(set(combos), {frozenset(f"agent_{i:02d}" for i in c) for c in itertools.combinations(range(10), 4)})
            for spec in batch:
                labels = [label for _, label in spec["agents"]]
                self.assertEqual(len(labels), 4)
                self.assertEqual(len(set(labels)), 4)

    def test_four_agents_one_arena_produce_one_match(self):
        specs, batches = build_exhaustive_specs(self.make_agents(4), self.make_arenas(1), 1, "/tmp/deadlock-test", 1000, 5000)
        self.assertEqual(len(specs), 1)
        self.assertEqual(len(batches), 1)

    def test_five_agents_one_arena_produce_five_unique_matches(self):
        specs, batches = build_exhaustive_specs(self.make_agents(5), self.make_arenas(1), 9, "/tmp/deadlock-test", 1000, 5000)
        self.assertEqual(len(specs), 5)
        combos = {frozenset(label for _, label in spec["agents"]) for spec in specs}
        self.assertEqual(len(combos), 5)

    def test_ten_agents_fifteen_arenas_produce_3150_matches(self):
        specs, batches = build_exhaustive_specs(self.make_agents(10), self.make_arenas(15), 11, "/tmp/deadlock-test", 1000, 5000)
        self.assertEqual(len(specs), 3150)
        self.assertEqual(len(batches), 15)
        self.assertTrue(all(len(batch) == 210 for batch in batches))
        self.assertEqual(len({spec["seed"] for spec in specs}), 3150)

    def test_twenty_one_agents_two_arenas_produce_11970_matches(self):
        specs, batches = build_exhaustive_specs(self.make_agents(21), self.make_arenas(2), 12, "/tmp/deadlock-test", 1000, 5000)
        self.assertEqual(len(specs), 11970)
        self.assertEqual([len(batch) for batch in batches], [5985, 5985])

    def test_every_match_has_four_distinct_seats(self):
        specs, _ = build_exhaustive_specs(self.make_agents(12), self.make_arenas(2), 42, "/tmp/deadlock-test", 1000, 5000)
        for spec in specs:
            labels = [label for _, label in spec["agents"]]
            self.assertEqual(len(labels), 4)
            self.assertEqual(len(set(labels)), 4)


    def test_duplicate_nested_entrypoint_labels_are_unique(self):
        entries = [
            ("/tmp/a/agent.py", "agent.py"),
            ("/tmp/b/agent.py", "untitled folder/agent.py"),
            ("/tmp/c/agent.py", "another folder/agent.py"),
            ("/tmp/d/agent.py", "agent.py"),
        ]
        labels = [label for _, label in _build_agent_labels(entries)]
        self.assertEqual(len(labels), len(set(labels)))
        self.assertEqual(labels[0], "agent")
        self.assertTrue(all(labels))

if __name__ == "__main__":
    unittest.main()


class HeroScheduleTests(unittest.TestCase):
    """Hero-only mode: the hero plays every match, so you stop paying for combinations of rivals."""

    def make_agents(self, count):
        bots = Path(__file__).parents[1] / "bots"
        names = ["starter.py", "rusher.py", "turtle.py", "idle.py", "starter.py", "rusher.py"]
        return [(str(bots / names[i % len(names)]), f"agent_{i:02d}") for i in range(count)]

    def make_arenas(self, count):
        return [{"name": f"arena_{i+1}"} for i in range(count)]

    def build(self, agents=6, arenas=3, hero=0, matches=24, seed=7):
        return build_hero_specs(self.make_agents(agents), self.make_arenas(arenas), hero, "turtle",
                                seed, "/tmp/deadlock-test", 1000, 5000, matches)

    def test_hero_seated_in_every_match_and_covers_all_four_corners(self):
        specs, _ = self.build()
        hero = self.make_agents(6)[0][1]
        for spec in specs:
            self.assertIn(hero, [label for _, label in spec["agents"]])
            self.assertEqual(spec["agents"][spec["hero_seat"]][1], hero)
        self.assertEqual({s["hero_seat"] for s in specs}, {0, 1, 2, 3})

    def test_count_rounds_up_to_whole_seat_rotations(self):
        specs, batches = self.build(matches=30)
        self.assertEqual(len(specs), 32)
        self.assertEqual(sum(len(b) for b in batches), 32)

    def test_ids_are_unique_deterministic_and_keep_the_arena_prefix(self):
        specs, _ = self.build(matches=24)
        again, _ = self.build(matches=24)
        ids = [s["match_id"] for s in specs]
        self.assertEqual(len(set(ids)), len(ids))
        self.assertEqual(ids, [s["match_id"] for s in again])
        for spec in specs:
            self.assertEqual(arena_index_of(spec["match_id"]), spec["arena_index"])

    def test_short_rival_field_is_padded_with_the_fill_bot(self):
        specs, _ = self.build(agents=2, matches=8)
        for spec in specs:
            labels = [label for _, label in spec["agents"]]
            self.assertEqual(len(labels), 4)
            self.assertEqual(len(set(labels)), 4)

    def test_large_rival_field_still_seats_exactly_four_distinct_agents(self):
        specs, _ = self.build(agents=6, matches=40)
        for spec in specs:
            self.assertEqual(len({label for _, label in spec["agents"]}), 4)

    def test_hero_mode_needs_a_hero_and_a_rival(self):
        with self.assertRaises(ValueError):
            build_hero_specs(self.make_agents(1), self.make_arenas(1), 0, "turtle", 1,
                             "/tmp/deadlock-test", 1000, 5000, 8)

    def test_checkpoint_identity_separates_the_two_schedules(self):
        labels = [label for _, label in self.make_agents(6)]
        names = [a["name"] for a in self.make_arenas(3)]
        hero = RunConfig({"mode": "hero", "matches": 30, "hero": "agent_00"}).fingerprint(labels, names)
        exhaustive = RunConfig({"mode": "exhaustive"}).fingerprint(labels, names)
        self.assertEqual(hero["mode"], "hero")
        self.assertEqual(hero["matches"], 32)          # 30 rounded up to whole rotations
        self.assertNotEqual(hero, exhaustive)
