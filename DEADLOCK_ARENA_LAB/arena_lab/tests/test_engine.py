import json, os, re, subprocess, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from arenagen import orbit
from engine import Arena, Match


def arena(walls=(), relays=((6, 5), (14, 6), (13, 14), (5, 13)), wells=((3, 8), (16, 11)), warden=None):
    spawns = {str(t): {"strider": list(orbit((1, 1))[t]), "bulwark": list(orbit((2, 2))[t])} for t in range(4)}
    return Arena({"walls": [list(w) for w in walls], "relays": [list(r) for r in relays], "wells": [list(w) for w in wells],
                  "spawns": spawns, "warden": warden or {"enabled": False}})


def mk(**kw):
    return Match(arena(**kw), ["a", "b", "c", "d"], seed=1)


def put(m, uid, x, y):
    u = m.units_by_id[uid]
    u.x, u.y = x, y
    return u


def step(m, t, acts=None, prio=None):
    m.begin_tick(t)
    raw = {tid: {"actions": a, "priority": (prio or {}).get(tid, [])} for tid, a in (acts or {}).items()}
    m.resolve(t, raw)


def mv(uid, d, s=1): return {"unit_id": uid, "action": "MOVE", "direction": d, "steps": s}
def atk(uid, tgt): return {"unit_id": uid, "action": "ATTACK", "target_unit_id": tgt}
def act(uid, a, **kw): return {"unit_id": uid, "action": a, **kw}


class Movement(unittest.TestCase):
    def test_competing_arrivals_fail(self):
        m = mk(); put(m, 11, 8, 8); put(m, 21, 10, 8)
        step(m, 1, {0: [mv(11, "E")], 1: [mv(21, "W")]})
        self.assertEqual(m.units_by_id[11].pos, (8, 8)); self.assertEqual(m.units_by_id[21].pos, (10, 8))

    def test_follow_succeeds_swap_fails(self):
        m = mk(); put(m, 11, 8, 8); put(m, 12, 9, 8)
        step(m, 1, {0: [mv(11, "E"), mv(12, "E")]})
        self.assertEqual((m.units_by_id[11].pos, m.units_by_id[12].pos), ((9, 8), (10, 8)))
        m = mk(); put(m, 11, 8, 8); put(m, 21, 9, 8)
        step(m, 1, {0: [mv(11, "E")], 1: [mv(21, "W")]})
        self.assertEqual((m.units_by_id[11].pos, m.units_by_id[21].pos), ((8, 8), (9, 8)))

    def test_stationary_blocks_and_wall_blocks_dash(self):
        m = mk(walls=[(10, 8)]); put(m, 11, 8, 8); put(m, 12, 9, 7)
        step(m, 1, {0: [mv(11, "E", 2)]})
        self.assertEqual(m.units_by_id[11].pos, (8, 8))
        m = mk(); put(m, 11, 8, 8); put(m, 12, 9, 8)
        step(m, 1, {0: [mv(11, "E", 2)]})
        self.assertEqual(m.units_by_id[11].pos, (8, 8))

    def test_bulwark_two_steps_is_invalid_wait(self):
        m = mk(); put(m, 12, 8, 8)
        step(m, 1, {0: [mv(12, "E", 2)]})
        self.assertEqual(m.units_by_id[12].pos, (8, 8)); self.assertEqual(m.teams[0].stats["invalid_ILLEGAL_MOVE_STEPS"], 1)

    def test_relay_is_impassable(self):
        m = mk(); put(m, 11, 5, 5)
        step(m, 1, {0: [mv(11, "E")]})
        self.assertEqual(m.units_by_id[11].pos, (5, 5))


class Combat(unittest.TestCase):
    def test_attack_hits_even_if_target_moves_and_costs_flux(self):
        m = mk(); put(m, 12, 8, 8); put(m, 21, 9, 8)
        step(m, 1, {0: [atk(12, 21)], 1: [mv(21, "E")]})
        self.assertEqual(m.units_by_id[21].hp, 4); self.assertEqual(m.teams[0].flux, 4)

    def test_two_allied_attackers_bonus(self):
        m = mk(); put(m, 11, 8, 8); put(m, 12, 10, 8); put(m, 21, 9, 8)
        step(m, 1, {0: [atk(11, 21), atk(12, 21)]})
        self.assertEqual(m.units_by_id[21].hp, 6 - 1 - 2 - 1)

    def test_simultaneous_death_and_no_move_when_killed(self):
        m = mk(); put(m, 11, 8, 8); put(m, 21, 9, 8); m.units_by_id[21].hp = 1
        step(m, 1, {0: [atk(11, 21)], 1: [mv(21, "E")]})
        self.assertFalse(m.units_by_id[21].alive); self.assertEqual(m.units_by_id[21].pos, (9, 8))

    def test_defend_reduces_two_and_no_consecutive(self):
        m = mk(); put(m, 12, 8, 8); put(m, 21, 9, 8); put(m, 22, 9, 9)
        step(m, 1, {0: [act(12, "DEFEND")], 1: [atk(21, 12)], 2: []})
        self.assertEqual(m.units_by_id[12].hp, 10)  # 1 dmg fully absorbed
        step(m, 2, {0: [act(12, "DEFEND")]})
        self.assertEqual(m.teams[0].stats["invalid_CONSECUTIVE_DEFEND"], 1)

    def test_attack_on_immune_invalid(self):
        m = mk(); put(m, 11, 8, 8); put(m, 21, 9, 8)
        m.units_by_id[21].immune_until = 5
        step(m, 1, {0: [atk(11, 21)]})
        self.assertEqual(m.units_by_id[21].hp, 6); self.assertEqual(m.teams[0].flux, 6)

    def test_unaffordable_second_action_becomes_wait_priority(self):
        m = mk(); m.teams[0].flux = 2; put(m, 11, 8, 8); put(m, 12, 8, 9); put(m, 21, 7, 8); put(m, 22, 9, 9)
        step(m, 1, {0: [atk(11, 21), atk(12, 22)]}, prio={0: [12, 11]})
        self.assertEqual(m.units_by_id[21].hp, 6); self.assertEqual(m.units_by_id[22].hp, 8)


class Objectives(unittest.TestCase):
    def test_capture_scores_one_point_per_two_ticks_and_contest_pauses(self):
        m = mk(); put(m, 11, 5, 5)
        step(m, 1, {0: [act(11, "CAPTURE", relay_id=0)]})
        self.assertEqual(m.relays[0]["owner"], 0); self.assertEqual(m.teams[0].flux, 5)
        for t in range(2, 6):
            step(m, t)
        self.assertEqual(m.teams[0].points, 2)  # ticks 2..5 = 4 uncontested ticks
        put(m, 21, 7, 5)
        step(m, 6); step(m, 7)
        self.assertEqual(m.teams[0].points, 2)

    def test_capture_clash_fails_both_and_costs(self):
        m = mk(); put(m, 11, 5, 5); put(m, 21, 7, 5)
        step(m, 1, {0: [act(11, "CAPTURE", relay_id=0)], 1: [act(21, "CAPTURE", relay_id=0)]})
        self.assertIsNone(m.relays[0]["owner"]); self.assertEqual((m.teams[0].flux, m.teams[1].flux), (5, 5))

    def test_harvest_cap_refill_and_empty(self):
        m = mk(); put(m, 11, 3, 8); m.teams[0].flux = 13
        step(m, 1, {0: [act(11, "HARVEST")]})
        self.assertEqual(m.teams[0].flux, 14); self.assertFalse(m.wells[0]["charged"])
        step(m, 2, {0: [act(11, "HARVEST")]})
        self.assertEqual(m.teams[0].stats["invalid_HARVEST_WELL_EMPTY"], 1)
        for t in range(3, 7): step(m, t)
        self.assertFalse(m.wells[0]["charged"])
        step(m, 7)  # harvest tick 1 + 6
        self.assertTrue(m.wells[0]["charged"])

    def test_flux_regen_every_three_ticks(self):
        m = mk()
        for t in (1, 2, 3): step(m, t)
        self.assertEqual(m.teams[0].flux, 7)

    def test_zone_damage_and_defend(self):
        m = mk(); put(m, 11, 1, 1)
        for t in range(1, 116): step(m, t)
        hp = m.units_by_id[11].hp
        self.assertEqual(hp, 6)
        step(m, 116)  # radius 14, (1,1) is distance 16 from nearest centre tile
        self.assertEqual(m.units_by_id[11].hp, 4)
        step(m, 117, {0: [act(11, "DEFEND")]})
        self.assertEqual(m.units_by_id[11].hp, 4)

    def test_scripted_pulse_damages_after_movement(self):
        m = Match(Arena({"relays": [[6, 5]], "wells": [], "spawns": {str(t): {"strider": list(orbit((1, 1))[t]), "bulwark": list(orbit((2, 2))[t])} for t in range(4)},
                         "warden": {"enabled": False, "scripted": [{"warn_tick": 1, "kind": "PULSE", "center": [8, 8]}]}}), list("abcd"), seed=1)
        put(m, 11, 8, 8); put(m, 12, 9, 8)
        step(m, 1, {0: [mv(11, "W", 2)]})   # announced at 1, deals damage at 2
        self.assertEqual(m.units_by_id[12].hp, 10)
        obs = None
        m.begin_tick(2); obs = m.observation(0)
        self.assertTrue(any(g["kind"] == "PULSE" and g["starts_at_tick"] == 2 for g in obs["warden_telegraphs"]))
        m.resolve(2, {0: {"actions": [mv(11, "E")], "priority": []}})  # unit 11 walks (6,8)->(7,8): still inside 3x3 around (8,8)
        self.assertEqual(m.units_by_id[12].hp, 8)


class Lifecycle(unittest.TestCase):
    def test_revival_after_four_ticks_immune_then_elimination(self):
        m = mk(); put(m, 11, 8, 8); put(m, 21, 9, 8); m.units_by_id[11].hp = 1
        step(m, 1, {1: [atk(21, 11)]})
        self.assertFalse(m.units_by_id[11].alive)
        for t in (2, 3, 4): step(m, t)
        self.assertFalse(m.units_by_id[11].alive)
        step(m, 5)
        u = m.units_by_id[11]
        self.assertTrue(u.alive and u.hp == 6 and u.pos == (1, 1) and u.immune(5) and u.immune(6) and not u.immune(7))

    def test_elimination_neutralises_relays_and_keeps_points(self):
        m = mk(); m.relays[0]["owner"] = 2; m.teams[2].points = 7
        m.teams[2].charge = False
        for uid in (31, 32):
            put(m, uid, 8 + (uid - 31), 8); m.units_by_id[uid].hp = 1
        put(m, 11, 8, 9); put(m, 12, 9, 9)
        step(m, 1, {0: [atk(11, 31), atk(12, 32)]})
        self.assertTrue(m.teams[2].eliminated); self.assertIsNone(m.relays[0]["owner"]); self.assertEqual(m.teams[2].points, 7)

    def test_ranking_survivors_by_points_then_hp(self):
        m = mk(); m.teams[0].points, m.teams[1].points, m.teams[2].points = 5, 5, 3
        m.units_by_id[21].hp = 1
        m.teams[3].elim_tick = 20; m.teams[3].units[0].alive = m.teams[3].units[1].alive = False
        order = [g[1] for g in m.ranking()]
        self.assertEqual(order, [[0], [1], [2], [3]])

    def test_tie_splits_points(self):
        m = mk()
        groups = m.ranking()
        self.assertEqual(groups[0][2], 2.5)


class ReplaySchema(unittest.TestCase):
    def test_viewer_validator_accepts_replay(self):
        viewer = os.path.join(os.path.dirname(__file__), "..", "..", "DEADLOCK_2026_Participant_Kit", "viewer", "index.html")
        if not os.path.exists(viewer):
            self.skipTest("kit viewer not next to arena_lab")
        with open(viewer, encoding="utf-8") as fh:
            s = fh.read()
        i = s.index("function validate(r)"); j = s.index("function teamColor")
        m = mk()
        for t in range(1, 8): step(m, t)
        js = "function point(p,w,h){return p&&Number.isInteger(p.x)&&Number.isInteger(p.y)&&p.x>=0&&p.y>=0&&p.x<w&&p.y<h}\n" + s[i:j] + \
             "\nconst r=JSON.parse(require('fs').readFileSync(0,'utf8'));console.log(validate(r));"
        out = subprocess.run(["node", "-e", js], input=json.dumps(m.replay()), capture_output=True, text=True)
        self.assertEqual(re.sub(r"\x1b\[[0-9;]*m", "", out.stdout).strip(), "true", out.stderr)


if __name__ == "__main__":
    unittest.main(verbosity=1)


class SpawnFormatCompatibility(unittest.TestCase):
    def test_list_of_team_spawn_objects(self):
        spawns = [
            {"team": 0, "strider": [1, 1], "bulwark": [2, 2]},
            {"team": 1, "strider": [18, 1], "bulwark": [17, 2]},
            {"team": 2, "strider": [1, 18], "bulwark": [2, 17]},
            {"team": 3, "strider": [18, 18], "bulwark": [17, 17]},
        ]
        a = Arena({"relays": [[6, 5], [14, 6], [13, 14], [5, 13]], "wells": [],
                   "spawns": spawns, "warden": {"enabled": False}})
        self.assertEqual(a.spawns[0]["STRIDER"], (1, 1))
        self.assertEqual(a.spawns[3]["BULWARK"], (17, 17))

    def test_flat_list_of_unit_spawn_objects(self):
        spawns = []
        for team, s, b in (
            (0, [1, 1], [2, 2]), (1, [18, 1], [17, 2]),
            (2, [1, 18], [2, 17]), (3, [18, 18], [17, 17])
        ):
            spawns.append({"team": team, "unit": "strider", "position": s})
            spawns.append({"team_id": team, "unit_type": "bulwark", "position": b})
        a = Arena({"relays": [[6, 5], [14, 6], [13, 14], [5, 13]], "wells": [],
                   "spawns": spawns, "warden": {"enabled": False}})
        self.assertEqual(a.spawns[2]["STRIDER"], (1, 18))
        self.assertEqual(a.spawns[1]["BULWARK"], (17, 2))

    def test_actual_extreme_01_crossfire_fixture(self):
        from pathlib import Path
        fixture = Path(__file__).parent / "fixtures" / "extreme_01_crossfire.json"
        data = json.loads(fixture.read_text(encoding="utf-8"))
        a = Arena(data, source=fixture.name)
        self.assertEqual((len(a.walls), len(a.relays), len(a.wells)), (68, 4, 8))
        self.assertEqual(a.spawns[0]["STRIDER"], (1, 1))
        self.assertEqual(a.spawns[0]["BULWARK"], (1, 2))
        self.assertEqual(a.spawns[3]["STRIDER"], (1, 18))
        self.assertEqual(a.spawns[3]["BULWARK"], (1, 17))

    def test_team_keyed_scout_alias_and_xy_objectives(self):
        spawns = {
            "0": {"scout": [1, 1], "bulwark": [1, 2]},
            "1": {"scout": [18, 1], "bulwark": [18, 2]},
            "2": {"scout": [18, 18], "bulwark": [18, 17]},
            "3": {"scout": [1, 18], "bulwark": [1, 17]},
        }
        data = {
            "walls": [{"x": 3, "y": 3}],
            "relays": [{"id": i, "x": x, "y": y} for i, (x, y) in enumerate(
                [(9, 4), (15, 9), (10, 15), (4, 10)])],
            "wells": [{"id": i, "x": x, "y": y} for i, (x, y) in enumerate(
                [(5, 5), (14, 5), (5, 14), (14, 14), (9, 1), (18, 9), (10, 18), (1, 10)])],
            "spawns": spawns, "warden": {"enabled": False},
        }
        a = Arena(data)
        self.assertEqual(a.spawns[0]["STRIDER"], (1, 1))
        self.assertEqual(a.spawns[3]["BULWARK"], (1, 17))
        self.assertEqual(len(a.relays), 4)
        self.assertEqual(len(a.wells), 8)

    def test_team_keyed_two_position_list(self):
        spawns = {
            "team_0": [[1, 1], [2, 2]], "team_1": [[18, 1], [17, 2]],
            "team_2": [[1, 18], [2, 17]], "team_3": [[18, 18], [17, 17]]
        }
        a = Arena({"relays": [[6, 5], [14, 6], [13, 14], [5, 13]], "wells": [],
                   "spawns": spawns, "warden": {"enabled": False}})
        self.assertEqual(a.spawns[0]["BULWARK"], (2, 2))


    def test_eight_coordinate_pair_spawn_list(self):
        # Canonical compact order: t0 S/B, t1 S/B, t2 S/B, t3 S/B.
        spawns = [[1, 1], [2, 2], [18, 1], [17, 2],
                  [1, 18], [2, 17], [18, 18], [17, 17]]
        a = Arena({"relays": [[6, 5], [14, 6], [13, 14], [5, 13]], "wells": [],
                   "spawns": spawns, "warden": {"enabled": False}})
        self.assertEqual(a.spawns[0]["STRIDER"], (1, 1))
        self.assertEqual(a.spawns[3]["BULWARK"], (17, 17))

    def test_compact_team_unit_position_spawn_records(self):
        spawns = [
            [0, "strider", [1, 1]], [0, "bulwark", [2, 2]],
            [1, "strider", [18, 1]], [1, "bulwark", [17, 2]],
            [2, "strider", [1, 18]], [2, "bulwark", [2, 17]],
            [3, "strider", [18, 18]], [3, "bulwark", [17, 17]],
        ]
        a = Arena({"relays": [[6, 5], [14, 6], [13, 14], [5, 13]], "wells": [],
                   "spawns": spawns, "warden": {"enabled": False}})
        self.assertEqual(a.spawns[2]["BULWARK"], (2, 17))


    def test_four_nested_team_spawn_pairs(self):
        spawns = [
            [[1, 1], [2, 2]], [[18, 1], [17, 2]],
            [[1, 18], [2, 17]], [[18, 18], [17, 17]]
        ]
        a = Arena({"relays": [[6, 5], [14, 6], [13, 14], [5, 13]], "wells": [],
                   "spawns": spawns, "warden": {"enabled": False}})
        self.assertEqual(a.spawns[1]["STRIDER"], (18, 1))
        self.assertEqual(a.spawns[2]["BULWARK"], (2, 17))
