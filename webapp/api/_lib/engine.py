"""DEADLOCK '26 local rules engine (approximation built from RULES.md / RULEBOOK.pdf).

This is NOT the official judge. Where the public rules are silent, the choice
made here is marked `ASSUMPTION` so you can find and change it.
"""
from __future__ import annotations

import hashlib
import json
import random
from collections import Counter, defaultdict, deque

W = H = 20
MAX_TICKS = 160
MAXHP = {"STRIDER": 6, "BULWARK": 10, "HUNTER": 4}
DMG = {"STRIDER": 1, "BULWARK": 2, "HUNTER": 1}
DIRS = {"N": (0, -1), "E": (1, 0), "S": (0, 1), "W": (-1, 0)}
CENTERS = ((9, 9), (10, 9), (9, 10), (10, 10))
CONTRACTIONS = ((111, 116, 14), (121, 126, 10), (131, 136, 7), (141, 146, 4), (151, 156, 2))
FLUX_START, FLUX_CAP = 6, 14
COST = {"ATTACK": 2, "DEFEND": 1, "CAPTURE": 1, "SCAN": 1, "MOVE": 0, "HARVEST": 0, "WAIT": 0}
ACTIONS = set(COST)
PLACE_POINTS = (4, 3, 2, 1)


def dist(a, b):
    return abs(a[0] - b[0]) + abs(a[1] - b[1])


def center_dist(p):
    return min(dist(p, c) for c in CENTERS)


def rot90(p):
    return (19 - p[1], p[0])


def inside(p):
    return 0 <= p[0] < W and 0 <= p[1] < H


class ArenaError(ValueError):
    pass


# --------------------------------------------------------------------------- arena
class Arena:
    """Arena loaded from JSON.

    Easiest format is an ASCII ``grid`` (20 strings of 20 chars):
      #  wall        R  relay        W  flux well       .  floor
      0-3  Strider spawn of team 0-3     a-d  Bulwark spawn of team 0-3
    Lists ``walls`` / ``relays`` / ``wells`` ([[x,y],...]) and ``spawns``
    ({"0": {"strider":[x,y], "bulwark":[x,y]}, ...}) are also accepted.
    """

    def __init__(self, data: dict, source: str = "<memory>"):
        self.source = source
        self.name = str(data.get("name", "arena"))
        self.max_ticks = max(1, min(int(data.get("max_ticks", MAX_TICKS)), MAX_TICKS))
        self.warden_cfg = data.get("warden", {})
        self.walls: set = set()
        self.relays: list = []
        self.wells: list = []
        self.spawns: dict = {t: {} for t in range(4)}
        # Accept the lab-native ASCII grid and the uploaded-map `terrain` alias.
        grid = data.get("grid", data.get("terrain"))
        if grid is not None:
            if not isinstance(grid, list) or len(grid) != H or any(not isinstance(r, str) or len(r) != W for r in grid):
                raise ArenaError(f"{source}: grid/terrain must be {H} rows of {W} characters")
            for y, row in enumerate(grid):
                for x, ch in enumerate(row):
                    p = (x, y)
                    if ch == "#":
                        self.walls.add(p)
                    elif ch == "R":
                        self.relays.append(p)
                    elif ch == "W":
                        self.wells.append(p)
                    elif ch in "0123":
                        self.spawns[int(ch)]["STRIDER"] = p
                    elif ch in "abcd":
                        self.spawns["abcd".index(ch)]["BULWARK"] = p
                    elif ch in (".", "H"):
                        # H is present in some uploaded map files but is not a
                        # terrain entity in this local simulator; preserve the
                        # tile as walkable floor instead of crashing the run.
                        continue
                    else:
                        raise ArenaError(f"{source}: unknown grid character {ch!r} at {x},{y}")
        # If explicit objective arrays are present, treat them as authoritative
        # instead of combining them with R/W glyphs from the terrain preview.
        if "relays" in data:
            self.relays.clear()
        if "wells" in data or "flux_wells" in data:
            self.wells.clear()
        for key, target, values in (
            ("walls", self.walls, data.get("walls", [])),
            ("relays", self.relays, data.get("relays", [])),
            ("wells", self.wells, data.get("wells", data.get("flux_wells", []))),
        ):
            for index, item in enumerate(values):
                # Arena packs use several equivalent point encodings:
                # [x, y], {x: x, y: y}, {position: [x, y]}, or
                # {position: {x: x, y: y}}. Do not assume every object
                # has a nested `position` key (that caused KeyError: position).
                if isinstance(item, dict):
                    point = item.get("position", item.get("coordinates", item.get("pos")))
                    if point is None and "x" in item and "y" in item:
                        point = [item["x"], item["y"]]
                    if point is None:
                        raise ArenaError(
                            f"{source}: {key}[{index}] must contain position, coordinates, pos, or x/y"
                        )
                    p = self._spawn_pos(point, f"{key}[{index}]")
                else:
                    p = self._spawn_pos(item, f"{key}[{index}]")
                if isinstance(target, set):
                    target.add(p)
                elif p not in target:
                    target.append(p)
        self._load_spawns(data.get("spawns", {}))
        self._validate()

    def _team_id(self, value):
        """Accept team ids as 0..3, '0'..'3', or 'team_0'..'team_3'."""
        if isinstance(value, str) and value.startswith("team_"):
            value = value.split("_", 1)[1]
        try:
            tid = int(value)
        except (TypeError, ValueError) as exc:
            raise ArenaError(f"{self.source}: invalid spawn team id {value!r}") from exc
        if tid not in range(4):
            raise ArenaError(f"{self.source}: spawn team id must be 0, 1, 2 or 3 (got {value!r})")
        return tid

    def _spawn_pos(self, value, label):
        if isinstance(value, dict):
            if "position" in value:
                value = value["position"]
            if isinstance(value, dict) and "x" in value and "y" in value:
                value = [value["x"], value["y"]]
        if not isinstance(value, (list, tuple)) or len(value) != 2:
            raise ArenaError(f"{self.source}: {label} spawn must be [x, y] or {{'x': x, 'y': y}}")
        try:
            return (int(value[0]), int(value[1]))
        except (TypeError, ValueError) as exc:
            raise ArenaError(f"{self.source}: invalid coordinates for {label} spawn: {value!r}") from exc

    def _load_spawns(self, raw):
        """Load both the lab's team->unit mapping and common list-based JSON forms.

        Supported dict forms:
          {"0": {"strider":[x,y], "bulwark":[x,y]}}
          {"team_0": [[strider_x,strider_y], [bulwark_x,bulwark_y]]}

        Supported list forms:
          [{"team":0,"strider":[x,y],"bulwark":[x,y]}, ...]
          [{"team":0,"unit":"strider","position":[x,y]}, ...]
        """
        if raw is None:
            return
        if isinstance(raw, dict):
            entries = raw.items()
            for team, spec in entries:
                tid = self._team_id(team)
                if isinstance(spec, (list, tuple)):
                    if len(spec) != 2:
                        raise ArenaError(f"{self.source}: team {team} spawn list must contain [strider, bulwark]")
                    self.spawns[tid]["STRIDER"] = self._spawn_pos(spec[0], f"team {tid} STRIDER")
                    self.spawns[tid]["BULWARK"] = self._spawn_pos(spec[1], f"team {tid} BULWARK")
                elif isinstance(spec, dict):
                    # Arena packs may call the STRIDER unit "scout" (and
                    # occasionally "hero"). Normalize aliases before loading.
                    aliases = {
                        "strider": "STRIDER", "scout": "STRIDER", "hero": "STRIDER",
                        "bulwark": "BULWARK", "tank": "BULWARK", "heavy": "BULWARK",
                    }
                    for raw_kind, position in spec.items():
                        kind = aliases.get(str(raw_kind).lower())
                        if kind:
                            self.spawns[tid][kind] = self._spawn_pos(position, f"team {tid} {kind}")
                else:
                    raise ArenaError(f"{self.source}: spawns for team {team} must be an object or two-position list")
            return
        if isinstance(raw, list):
            # Compact legacy form: eight coordinate pairs in team order:
            # team 0 Strider, team 0 Bulwark, team 1 Strider, team 1 Bulwark,
            # ... team 3 Bulwark. This is a common representation in generated
            # arena packs that store only the eight spawn coordinates.
            if len(raw) == 8 and all(
                isinstance(item, (list, tuple)) and len(item) == 2
                and all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in item)
                for item in raw
            ):
                for index, item in enumerate(raw):
                    tid = index // 2
                    kind = "STRIDER" if index % 2 == 0 else "BULWARK"
                    self.spawns[tid][kind] = self._spawn_pos(item, f"team {tid} {kind}")
                return
            # Nested team form: four entries, each [strider_position, bulwark_position].
            if len(raw) == 4 and all(
                isinstance(team_pair, (list, tuple)) and len(team_pair) == 2
                and all(isinstance(pos, (list, tuple)) and len(pos) == 2 for pos in team_pair)
                for team_pair in raw
            ):
                for tid, team_pair in enumerate(raw):
                    self.spawns[tid]["STRIDER"] = self._spawn_pos(team_pair[0], f"team {tid} STRIDER")
                    self.spawns[tid]["BULWARK"] = self._spawn_pos(team_pair[1], f"team {tid} BULWARK")
                return
            for index, item in enumerate(raw):
                # Compact unit record forms:
                # [team, "strider", [x,y]] or [team, "strider", x, y]
                # [team, [strider_x,strider_y], [bulwark_x,bulwark_y]]
                if isinstance(item, (list, tuple)):
                    if len(item) == 3 and isinstance(item[1], str):
                        team, kind, position = item
                        tid = self._team_id(team)
                        kind = str(kind).lower()
                        if kind.endswith("_spawn"):
                            kind = kind[:-6]
                        if kind not in ("strider", "bulwark"):
                            raise ArenaError(f"{self.source}: spawn list item {index} has unsupported unit type {kind!r}")
                        self.spawns[tid][kind.upper()] = self._spawn_pos(position, f"team {tid} {kind}")
                        continue
                    if len(item) == 4 and isinstance(item[1], str):
                        team, kind, x, y = item
                        tid = self._team_id(team)
                        kind = str(kind).lower()
                        if kind not in ("strider", "bulwark"):
                            raise ArenaError(f"{self.source}: spawn list item {index} has unsupported unit type {kind!r}")
                        self.spawns[tid][kind.upper()] = self._spawn_pos([x, y], f"team {tid} {kind}")
                        continue
                    if len(item) == 3 and isinstance(item[1], (list, tuple)) and isinstance(item[2], (list, tuple)):
                        team, strider, bulwark = item
                        tid = self._team_id(team)
                        self.spawns[tid]["STRIDER"] = self._spawn_pos(strider, f"team {tid} STRIDER")
                        self.spawns[tid]["BULWARK"] = self._spawn_pos(bulwark, f"team {tid} BULWARK")
                        continue
                    raise ArenaError(
                        f"{self.source}: unsupported compact spawn list item {index}; use eight [x,y] pairs "
                        "in team/unit order or [team, unit, position] records"
                    )
                if not isinstance(item, dict):
                    raise ArenaError(
                        f"{self.source}: spawn list item {index} must be an object or a supported coordinate array"
                    )
                team = item.get("team", item.get("team_id", item.get("team_index")))
                if team is None:
                    raise ArenaError(f"{self.source}: spawn list item {index} is missing its team/team_id")
                tid = self._team_id(team)
                # One record per team containing both unit positions.
                if "strider" in item or "bulwark" in item:
                    for kind in ("strider", "bulwark"):
                        if kind in item:
                            self.spawns[tid][kind.upper()] = self._spawn_pos(item[kind], f"team {tid} {kind}")
                    continue
                # One record per unit, e.g. {team: 0, unit: 'strider', position: [x,y]}.
                kind = item.get("unit", item.get("kind", item.get("unit_type", item.get("character", item.get("role")))))
                if isinstance(kind, str):
                    kind = kind.lower()
                    if kind.endswith("_spawn"):
                        kind = kind[:-6]
                    if kind in ("hero", "scout"):
                        kind = "strider"
                    if kind in ("tank", "heavy"):
                        kind = "bulwark"
                if kind not in ("strider", "bulwark"):
                    raise ArenaError(f"{self.source}: spawn list item {index} has unsupported unit type {kind!r}")
                position = item.get("position", item.get("coordinates", item.get("pos")))
                if position is None and "x" in item and "y" in item:
                    position = [item["x"], item["y"]]
                self.spawns[tid][kind.upper()] = self._spawn_pos(position, f"team {tid} {kind}")
            return
        raise ArenaError(f"{self.source}: 'spawns' must be an object or a list of spawn objects, not {type(raw).__name__}")

    def _validate(self):
        seen = {}
        for label, pts in (("wall", self.walls), ("relay", self.relays), ("well", self.wells)):
            for p in pts:
                if not inside(p):
                    raise ArenaError(f"{self.source}: {label} {p} is outside the 20x20 board")
                if p in seen:
                    raise ArenaError(f"{self.source}: {label} and {seen[p]} overlap at {p}")
                seen[p] = label
        if not 1 <= len(self.relays) <= 16 or len(self.wells) > 32 or len(self.walls) > 400:
            raise ArenaError(f"{self.source}: too many/few relays, wells or walls")
        for t in range(4):
            for kind in ("STRIDER", "BULWARK"):
                p = self.spawns[t].get(kind)
                if p is None:
                    raise ArenaError(f"{self.source}: team {t} has no {kind} spawn")
                if not inside(p) or p in seen:
                    raise ArenaError(f"{self.source}: bad {kind} spawn {p} for team {t}")
                seen[p] = f"spawn{t}"
        # every relay must be reachable from every spawn (relay-adjacent tile)
        for t in range(4):
            reach = self._flood(self.spawns[t]["STRIDER"])
            for r in self.relays:
                if not any((r[0] + dx, r[1] + dy) in reach for dx, dy in DIRS.values()):
                    raise ArenaError(f"{self.source}: relay {r} unreachable from team {t} spawn")

    def _flood(self, start):
        block = self.walls | set(self.relays)
        seen, q = {start}, deque([start])
        while q:
            x, y = q.popleft()
            for dx, dy in DIRS.values():
                n = (x + dx, y + dy)
                if inside(n) and n not in block and n not in seen:
                    seen.add(n)
                    q.append(n)
        return seen

    def to_grid(self):
        rows = [["."] * W for _ in range(H)]
        for x, y in self.walls:
            rows[y][x] = "#"
        for x, y in self.relays:
            rows[y][x] = "R"
        for x, y in self.wells:
            rows[y][x] = "W"
        for t in range(4):
            x, y = self.spawns[t]["STRIDER"]
            rows[y][x] = str(t)
            x, y = self.spawns[t]["BULWARK"]
            rows[y][x] = "abcd"[t]
        return ["".join(r) for r in rows]

    @classmethod
    def load(cls, path):
        with open(path, encoding="utf-8") as fh:
            return cls(json.load(fh), source=str(path))


# --------------------------------------------------------------------------- entities
class Unit:
    __slots__ = ("id", "team", "kind", "x", "y", "hp", "alive", "immune_until", "last_defend", "can_act_from", "def_left", "spawn")

    def __init__(self, uid, team, kind, pos, can_act_from=0):
        self.id, self.team, self.kind = uid, team, kind
        self.x, self.y = pos
        self.hp = MAXHP[kind]
        self.alive = True
        self.immune_until = -1
        self.last_defend = -99
        self.can_act_from = can_act_from
        self.def_left = 0
        self.spawn = pos

    @property
    def pos(self):
        return (self.x, self.y)

    def immune(self, t):
        return t <= self.immune_until

    def wire(self, t):
        return {"id": self.id, "team_id": self.team, "kind": self.kind, "x": self.x, "y": self.y, "hp": self.hp, "immune": self.immune(t)}


class Team:
    def __init__(self, tid, name, units):
        self.id, self.name, self.units = tid, name, units
        self.flux = FLUX_START
        self.points = 0
        self.charge = True
        self.queue: list = []
        self.scan_next = False
        self.scan_active = False
        self.elim_tick = None
        self.player_deaths = 0
        self.stats = Counter()

    @property
    def eliminated(self):
        return self.elim_tick is not None

    def living(self):
        return [u for u in self.units if u.alive]


# --------------------------------------------------------------------------- match
class Match:
    def __init__(self, arena: Arena, names, seed=0, match_id="lab-match"):
        self.arena, self.match_id = arena, match_id
        self.rng = random.Random(seed)
        self.t = 0
        self.finished = False
        self.units_by_id = {}
        self.teams = []
        for tid in range(4):
            units = []
            for kind, off in (("STRIDER", 11), ("BULWARK", 12)):
                u = Unit(tid * 10 + off, tid, kind, arena.spawns[tid][kind])
                units.append(u)
                self.units_by_id[u.id] = u
            self.teams.append(Team(tid, names[tid], units))
        self.relays = [{"id": i, "pos": p, "owner": None, "counter": 0, "changed": -1} for i, p in enumerate(arena.relays)]
        self.wells = [{"id": i, "pos": p, "charged": True, "avail": None} for i, p in enumerate(arena.wells)]
        self.hunters: list = []
        self.next_hunter_id = 100
        self.pending_hunts: list = []  # (arrive_tick, pos)
        self.telegraphs: list = []
        self.drops: dict = {}
        self.events: list = []
        self.trace: dict = {}
        self.frames: list = []
        self.dead_ticks: dict = {}
        self._init_warden()

    # ------------------------------------------------------------- warden
    def _init_warden(self):
        cfg = {"enabled": True, "pulse": [10, 7, 14], "seal": [18, 15, 28], "corrupt": [28, 20, 36], "hunt": [32, 28, 48], "max_hunters": 4}
        cfg.update(self.arena.warden_cfg)
        self.wcfg = cfg
        self.w_next = {}
        for kind in ("pulse", "seal", "corrupt", "hunt"):
            first = cfg[kind][0]
            self.w_next[kind] = first + self.rng.randint(0, 3)

    def _targets(self):
        return [u for tm in self.teams for u in tm.living()]

    def _free_tile(self, p, t=None):
        if not inside(p) or p in self.arena.walls or p in {r["pos"] for r in self.relays}:
            return False
        return not any(u.alive and u.pos == p for u in self._all_units())

    def _all_units(self):
        return [u for tm in self.teams for u in tm.units] + self.hunters

    def _announce(self, t):
        cfg = self.wcfg
        scripted = [e for e in cfg.get("scripted", []) if e.get("warn_tick") == t]
        for e in scripted:
            self._add_telegraph(t, e["kind"].upper(), e)
        if not cfg.get("enabled", True):
            return
        for kind in ("pulse", "seal", "corrupt", "hunt"):
            if t >= self.w_next[kind]:
                _, lo, hi = cfg[kind]
                self.w_next[kind] = t + self.rng.randint(lo, hi)
                self._add_telegraph(t, kind.upper(), {})

    def _add_telegraph(self, t, kind, spec):
        targets = self._targets()
        rng = self.rng
        if kind == "PULSE":
            if "center" in spec:
                c = tuple(spec["center"])
            elif targets:  # ASSUMPTION: Warden pulses are aimed at a random living player unit, +-1 jitter
                u = rng.choice(targets)
                c = (min(19, max(0, u.x + rng.randint(-1, 1))), min(19, max(0, u.y + rng.randint(-1, 1))))
            else:
                return
            tiles = [(c[0] + dx, c[1] + dy) for dx in (-1, 0, 1) for dy in (-1, 0, 1) if inside((c[0] + dx, c[1] + dy))]
            tg = dict(kind="PULSE", starts_at_tick=t + 1, ends_after_tick=t + 1, center=c, relay_id=None, tiles=tiles)
        elif kind == "SEAL":
            if "tiles" in spec:
                tiles = [tuple(p) for p in spec["tiles"]]
            else:
                anchor = rng.choice(targets).pos if targets else (rng.randint(2, 17), rng.randint(2, 17))
                horiz = rng.random() < 0.5
                occupied = {u.pos for u in self._all_units() if u.alive}
                block = self.arena.walls | {r["pos"] for r in self.relays}
                tiles = []
                for i in range(-1, 3):
                    p = (anchor[0] + (i if horiz else 0), anchor[1] + (0 if horiz else i))
                    if inside(p) and p not in block and p not in occupied:
                        tiles.append(p)
                if not tiles:
                    return
            tg = dict(kind="SEAL", starts_at_tick=t + 1, ends_after_tick=t + 2, center=None, relay_id=None, tiles=tiles)
        elif kind == "CORRUPT":
            owned = [r for r in self.relays if r["owner"] is not None]
            if "relay_id" in spec:
                r = self.relays[spec["relay_id"]]
            else:  # ASSUMPTION: prefers a currently owned relay
                r = rng.choice(owned or self.relays)
            tg = dict(kind="CORRUPT", starts_at_tick=t + 1, ends_after_tick=t + 2, center=None, relay_id=r["id"], tiles=[r["pos"]])
        elif kind == "HUNT":
            live_h = len(self.hunters) + len(self.pending_hunts)
            if live_h >= self.wcfg.get("max_hunters", 4):
                return
            if "tile" in spec:
                p = tuple(spec["tile"])
            else:
                p = None
                for _ in range(40):
                    a = rng.choice(targets).pos if targets else (10, 10)
                    cand = (a[0] + rng.randint(-6, 6), a[1] + rng.randint(-6, 6))
                    if dist(cand, a) >= 3 and self._free_tile(cand):
                        p = cand
                        break
                if p is None:
                    return
            self.pending_hunts.append((t + 3, p))
            tg = dict(kind="HUNT", starts_at_tick=t + 3, ends_after_tick=t + 3, center=p, relay_id=None, tiles=[p])
        else:
            return
        self.telegraphs.append(tg)
        self.events.append({"tick": t, "type": "WARDEN", "kind": kind, "tiles": [list(p) for p in tg["tiles"]], "starts": tg["starts_at_tick"]})

    def _active(self, t, kind):
        return [g for g in self.telegraphs if g["kind"] == kind and g["starts_at_tick"] <= t <= g["ends_after_tick"]]

    # ------------------------------------------------------------- tick opening
    def begin_tick(self, t):
        self.t = t
        for r in self.wells:
            if not r["charged"] and r["avail"] is not None and r["avail"] <= t:
                r["charged"], r["avail"] = True, None
        for tm in self.teams:
            tm.scan_active, tm.scan_next = tm.scan_next, False
        # hunters arrive
        for arrive, pos in [x for x in self.pending_hunts if x[0] == t]:
            self.pending_hunts.remove((arrive, pos))
            spot = pos
            if not self._free_tile(spot):
                spot = next((q for q in ((pos[0] + dx, pos[1] + dy) for dx, dy in DIRS.values()) if self._free_tile(q)), None)
            if spot is not None:
                h = Unit(self.next_hunter_id, None, "HUNTER", spot, can_act_from=t + 1)
                self.next_hunter_id += 1
                self.hunters.append(h)
                self.units_by_id[h.id] = h
                self.events.append({"tick": t, "type": "HUNTER_SPAWN", "pos": list(spot)})
        # revivals
        for tm in self.teams:
            for q in list(tm.queue):
                if q["due"] > t:
                    continue
                u, spot = q["unit"], q["unit"].spawn
                if self._free_tile(spot):
                    u.alive, u.hp, u.x, u.y = True, MAXHP[u.kind], *spot
                    u.immune_until = t + 1
                    tm.queue.remove(q)
                    self.events.append({"tick": t, "type": "REVIVE", "team": tm.id, "unit": u.id})
                else:
                    q["due"], q["tries"] = t + 1, q["tries"] + 1
                    if q["tries"] > 3:
                        tm.queue.remove(q)
        self._announce(t)
        self.telegraphs = [g for g in self.telegraphs if g["ends_after_tick"] >= t]

    # ------------------------------------------------------------- observation
    def zone_radius(self, t):
        for warn, start, radius in reversed(CONTRACTIONS):
            if t >= start:
                return radius
        return None

    def _relay_contested(self, r):
        owner = r["owner"]
        for tm in self.teams:
            if tm.id == owner:
                continue
            for u in tm.living():
                if dist(u.pos, r["pos"]) <= 1:
                    return True
        return False

    def observation(self, tid):
        t, tm = self.t, self.teams[tid]
        radius = 10 if tm.scan_active else 5
        mine = tm.living()
        enemies = []
        for u in self._all_units():
            if not u.alive or u.team == tid:
                continue
            if any(dist(u.pos, m.pos) <= radius for m in mine):
                enemies.append(u.wire(t))
        terrain = [{"x": x, "y": y, "kind": "WALL", "object_id": None} for x, y in sorted(self.arena.walls)]
        terrain += [{"x": r["pos"][0], "y": r["pos"][1], "kind": "CONTROL_RELAY", "object_id": r["id"]} for r in self.relays]
        terrain += [{"x": w["pos"][0], "y": w["pos"][1], "kind": "FLUX_WELL", "object_id": w["id"]} for w in self.wells]
        corrupt_ids = {g["relay_id"] for g in self._active(t, "CORRUPT")}
        relays = [{"id": r["id"], "x": r["pos"][0], "y": r["pos"][1], "owner_team_id": r["owner"], "contested": self._relay_contested(r),
                   "corrupted": r["id"] in corrupt_ids, "uncontested_owner_ticks": min(255, r["counter"])} for r in self.relays]
        wells = [{"id": w["id"], "position": {"x": w["pos"][0], "y": w["pos"][1]}, "charged": w["charged"], "available_from_tick": w["avail"]} for w in self.wells]
        tele = []
        for g in self.telegraphs:
            horizon = 3 if g["kind"] == "HUNT" else 1
            if g["starts_at_tick"] <= t + horizon and g["ends_after_tick"] >= t:
                tele.append({"kind": g["kind"], "starts_at_tick": g["starts_at_tick"], "ends_after_tick": g["ends_after_tick"],
                             "center": None if g["center"] is None else {"x": g["center"][0], "y": g["center"][1]},
                             "relay_id": g["relay_id"], "tiles": [{"x": p[0], "y": p[1]} for p in g["tiles"]]})
        phase = None
        if t >= CONTRACTIONS[0][0]:
            nxt = next(({"warning_at_tick": w, "starts_at_tick": s, "safe_radius": r} for w, s, r in CONTRACTIONS if s > t and t >= w), None)
            phase = {"safe_zone_center_tiles": [{"x": x, "y": y} for x, y in CENTERS], "safe_radius": self.zone_radius(t) or 40,
                     "hazard_damage": 2, "next_contraction": nxt}
        return {"match_id": self.match_id, "tick": t,
                "team": {"id": tid, "flux": tm.flux, "units": [u.wire(t) for u in tm.units if u.alive]},
                "visible_enemies": enemies, "terrain": terrain, "wells": wells, "relays": relays,
                "warden_telegraphs": tele, "phase_four": phase}

    # ------------------------------------------------------------- validation
    def _validate(self, tm, u, a, flux, t):
        kind = a.get("action")
        if kind not in ACTIONS:
            return False, "UNKNOWN_ACTION"
        if COST[kind] > flux:
            return False, "UNAFFORDABLE_" + kind
        if kind == "MOVE":
            steps = a.get("steps")
            if a.get("direction") not in DIRS or type(steps) is not int or not 1 <= steps <= (2 if u.kind == "STRIDER" else 1):
                return False, "ILLEGAL_MOVE_STEPS"
        elif kind == "ATTACK":
            tgt = self.units_by_id.get(a.get("target_unit_id"))
            if u.immune(t):
                return False, "ATTACK_WHILE_IMMUNE"
            if tgt is None or not tgt.alive or tgt.team == u.team:
                return False, "BAD_ATTACK_TARGET"
            if dist(u.pos, tgt.pos) != 1:
                return False, "ATTACK_NOT_ADJACENT"
            if tgt.immune(t):
                return False, "ATTACK_IMMUNE_TARGET"
        elif kind == "DEFEND":
            if u.last_defend == t - 1:
                return False, "CONSECUTIVE_DEFEND"
        elif kind == "HARVEST":
            w = next((w for w in self.wells if w["pos"] == u.pos), None)
            if w is None:
                return False, "HARVEST_NOT_ON_WELL"
            if not w["charged"]:
                return False, "HARVEST_WELL_EMPTY"
        elif kind == "CAPTURE":
            r = self.relays[a["relay_id"]] if type(a.get("relay_id")) is int and 0 <= a["relay_id"] < len(self.relays) else None
            if u.immune(t):
                return False, "CAPTURE_WHILE_IMMUNE"
            if r is None or dist(u.pos, r["pos"]) != 1:
                return False, "CAPTURE_NOT_ADJACENT"
            if r["owner"] == tm.id:
                return False, "CAPTURE_ALREADY_OWNED"
        return True, None

    # ------------------------------------------------------------- hunter AI
    def _hunter_plan(self, h, t):
        """ASSUMPTION: a Hunter attacks the weakest adjacent player, else walks toward the nearest one."""
        players = [u for u in self._targets() if u.team is not None]
        if not players or t < h.can_act_from:
            return None, None
        adj = [p for p in players if dist(h.pos, p.pos) == 1 and not p.immune(t)]
        if adj:
            return "ATTACK", min(adj, key=lambda p: (p.hp, p.id))
        tgt = min(players, key=lambda p: (dist(h.pos, p.pos), p.id))
        block = self.arena.walls | {r["pos"] for r in self.relays} | {p for g in self._active(t, "SEAL") for p in g["tiles"]}
        prev, q = {h.pos: None}, deque([h.pos])
        while q:
            cur = q.popleft()
            if cur == tgt.pos:
                break
            for dx, dy in DIRS.values():
                n = (cur[0] + dx, cur[1] + dy)
                if inside(n) and n not in prev and (n not in block):
                    prev[n] = cur
                    q.append(n)
        if tgt.pos not in prev:
            return None, None
        step = tgt.pos
        while prev[step] is not None and prev[step] != h.pos:
            step = prev[step]
        return "MOVE", step

    # ------------------------------------------------------------- resolution
    def resolve(self, t, raw):
        self.t = t
        byid = self.units_by_id
        alive_start = {u.id for u in self._all_units() if u.alive}
        for u in self._all_units():
            u.def_left = 0
        trace = {}
        plans = {}
        # 1. parse, validate, reserve Flux in priority order
        for tm in self.teams:
            if tm.eliminated:
                continue
            tr = trace[tm.id] = {"flux": tm.flux, "units": [], "events": []}
            living = tm.living()
            bundle = raw.get(tm.id)
            acts, prio = {}, []
            if isinstance(bundle, dict):
                for a in bundle.get("actions", []):
                    acts.setdefault(a.get("unit_id"), a)
                prio = bundle.get("priority", [])
            order = [u for pid in prio for u in living if u.id == pid]
            order += [u for u in sorted(living, key=lambda u: u.kind != "STRIDER") if u not in order]
            flux = tm.flux
            for u in order:
                a = acts.get(u.id, {"unit_id": u.id, "action": "WAIT"})
                ok, why = self._validate(tm, u, a, flux, t)
                entry = {"id": u.id, "kind": u.kind, "pos": list(u.pos), "hp": u.hp, "requested": _fmt(a), "valid": ok, "reason": why}
                if not ok:
                    tm.stats["invalid_" + why] += 1
                    tm.stats["invalid_total"] += 1
                    a = {"unit_id": u.id, "action": "WAIT"}
                else:
                    flux -= COST[a["action"]]
                entry["final"] = _fmt(a)
                tr["units"].append(entry)
                plans[u.id] = (u, a)
            tm.flux = flux
            if all(plans[u.id][1]["action"] == "WAIT" for u in living) and living:
                tm.stats["wait_both"] += 1
            if tm.flux < 2:
                tm.stats["low_flux_ticks"] += 1
        # 2. DEFEND + attacks (simultaneous, resolved before movement)
        hunter_moves = {}
        attacks = []
        for u, a in plans.values():
            if a["action"] == "DEFEND":
                u.last_defend, u.def_left = t, 2
                self.teams[u.team].stats["defends"] += 1
            elif a["action"] == "ATTACK":
                attacks.append((u, byid[a["target_unit_id"]]))
                self.teams[u.team].stats["attacks"] += 1
            elif a["action"] == "SCAN":
                self.teams[u.team].scan_next = True
                self.teams[u.team].stats["scans"] += 1
        for h in list(self.hunters):
            what, arg = self._hunter_plan(h, t)
            if what == "ATTACK":
                attacks.append((h, arg))
            elif what == "MOVE":
                hunter_moves[h.id] = arg
        fx = {"attacks": [[a.x, a.y, g.x, g.y, a.team] for a, g in attacks],
              "defends": [u.id for u, a in plans.values() if a["action"] == "DEFEND"], "harvests": []}
        by_target = defaultdict(list)
        for att, tgt in attacks:
            by_target[tgt.id].append(att)
        taken = defaultdict(Counter)       # unit id -> source -> damage after defence
        attackers_of = defaultdict(set)    # unit id -> attacker team ids ("H" for hunter)
        defended_amount = Counter()
        for tid, atts in by_target.items():
            tgt = byid[tid]
            src = Counter()
            for a in atts:
                src["HUNTER" if a.kind == "HUNTER" else "ATTACK"] += DMG[a.kind]
                attackers_of[tid].add("H" if a.kind == "HUNTER" else a.team)
                if a.team is not None:
                    self.teams[a.team].stats["attack_damage_attempted"] += DMG[a.kind]
            for team_id, n in Counter(a.team for a in atts if a.team is not None).items():
                if n >= 2:
                    src["ATTACK"] += 1  # two allied attackers on one target: +1 combined
            cut = min(tgt.def_left, sum(src.values()))
            tgt.def_left -= cut
            defended_amount[tid] += cut
            for key in sorted(src, key=lambda k: -src[k]):
                take = min(src[key], cut)
                src[key] -= take
                cut -= take
            taken[tid].update(+src)
        for tid, c in taken.items():
            tgt = byid[tid]
            tgt.hp -= sum(c.values())
            if tgt.team is not None:
                for k, v in c.items():
                    self.teams[tgt.team].stats["dmg_taken_" + k] += v
            for team_id in attackers_of[tid]:
                if team_id != "H" and sum(c.values()):
                    self.teams[team_id].stats["dmg_dealt_to_hunters" if tgt.team is None else "dmg_dealt"] += sum(c.values())
        for u in self._all_units():
            if u.alive and u.hp <= 0:
                u.alive = False  # killed in combat: does not move this tick
        # 3. simultaneous movement
        intents, paths = {}, {}
        block = self.arena.walls | {r["pos"] for r in self.relays} | {p for g in self._active(t, "SEAL") for p in g["tiles"]}
        occupant = {u.pos: u for u in self._all_units() if u.alive}
        movers = {}
        for u, a in plans.values():
            if u.alive and a["action"] == "MOVE":
                movers[u.id] = (u, a["direction"], a["steps"])
        for h in self.hunters:
            if h.alive and h.id in hunter_moves:
                p = hunter_moves[h.id]
                d = next(k for k, v in DIRS.items() if (h.x + v[0], h.y + v[1]) == p)
                movers[h.id] = (h, d, 1)
        for uid, (u, d, steps) in movers.items():
            dx, dy = DIRS[d]
            path = [(u.x + dx * i, u.y + dy * i) for i in range(1, steps + 1)]
            bad = any((not inside(p)) or p in block for p in path)
            if not bad and steps == 2:
                mid = occupant.get(path[0])
                bad = mid is not None and mid.id not in movers
            if bad:
                if u.team is not None:
                    self.teams[u.team].stats["moves_blocked"] += 1
                continue
            intents[uid] = path[-1]
        ok = set(intents)
        while True:  # greatest fixed point: every failing mover is removed in the same pass
            count = Counter(intents[i] for i in ok)
            failing = set()
            for uid in ok:
                d = intents[uid]
                o = occupant.get(d)
                fail = count[d] > 1  # competing arrivals all fail
                if not fail and o is not None and o.id != uid:
                    fail = (o.id not in ok) or intents.get(o.id) == byid[uid].pos  # stationary occupant, or opposing swap
                if fail:
                    failing.add(uid)
            if not failing:
                break
            ok -= failing
        for uid in intents:
            u = byid[uid]
            if u.team is not None and uid not in ok:
                self.teams[u.team].stats["moves_blocked"] += 1
        for uid in ok:
            byid[uid].x, byid[uid].y = intents[uid]
        for tm in self.teams:
            for u in tm.living():
                if u.pos in self.drops:
                    tm.flux = min(FLUX_CAP, tm.flux + self.drops.pop(u.pos))
        # 4. safe-zone then PULSE damage (after movement)
        radius = self.zone_radius(t)
        pulses = self._active(t, "PULSE")
        hazard = defaultdict(Counter)
        for tm in self.teams:
            for u in tm.living():
                if u.immune(t):
                    continue
                zone = 2 if radius is not None and center_dist(u.pos) > radius else 0
                pulse = 2 * sum(1 for g in pulses if u.pos in g["tiles"])
                for key, amt in (("ZONE", zone), ("PULSE", pulse)):
                    cut = min(u.def_left, amt)
                    u.def_left -= cut
                    defended_amount[u.id] += cut
                    if amt - cut:
                        hazard[u.id][key] += amt - cut
        for uid, c in hazard.items():
            u = byid[uid]
            u.hp -= sum(c.values())
            taken[uid].update(c)
            for k, v in c.items():
                self.teams[u.team].stats["dmg_taken_" + k] += v
            if c["PULSE"]:
                self.teams[u.team].stats["pulse_hits"] += 1
            if c["ZONE"]:
                self.teams[u.team].stats["zone_hits"] += 1
        for tm in self.teams:
            for u in tm.living():
                if u.hp <= 0:
                    u.alive = False
        # 5. HARVEST
        for u, a in plans.values():
            if a["action"] == "HARVEST" and u.alive:
                w = next(w for w in self.wells if w["pos"] == u.pos)
                tm = self.teams[u.team]
                gain = min(3, FLUX_CAP - tm.flux)
                tm.flux += gain
                tm.stats["flux_wasted"] += 3 - gain
                tm.stats["harvests"] += 1
                w["charged"], w["avail"] = False, t + 6
                fx["harvests"].append(u.id)
        # 6. CAPTURE (competing teams all fail)
        want = defaultdict(set)
        for u, a in plans.values():
            if a["action"] == "CAPTURE":
                if u.alive:
                    want[a["relay_id"]].add(u.team)
                else:
                    self.teams[u.team].stats["capture_fail"] += 1
        for rid, teams in want.items():
            r = self.relays[rid]
            if len(teams) == 1:
                new = next(iter(teams))
                self.events.append({"tick": t, "type": "CAPTURE", "relay": rid, "team": new, "prev_owner": r["owner"]})
                if r["owner"] is not None:
                    self.teams[r["owner"]].stats["relays_lost"] += 1
                r["owner"], r["counter"], r["changed"] = new, 0, t
                self.teams[new].stats["captures"] += 1
                self.teams[new].stats.setdefault("first_capture_tick", t)
            else:
                for tid in teams:
                    self.teams[tid].stats["capture_fail"] += 1
                self.events.append({"tick": t, "type": "CAPTURE_CLASH", "relay": rid, "teams": sorted(teams)})
        # 7. relay scoring
        corrupt_ids = {g["relay_id"] for g in self._active(t, "CORRUPT")}
        for r in self.relays:
            if r["owner"] is None or r["changed"] == t:
                continue
            st = self.teams[r["owner"]].stats
            st["relay_owned_ticks"] += 1
            if self._relay_contested(r):
                st["relay_contested_ticks"] += 1
            elif r["id"] in corrupt_ids:
                st["relay_corrupt_ticks"] += 1
            else:
                r["counter"] += 1
                if r["counter"] % 2 == 0:
                    self.teams[r["owner"]].points += 1
        # 8. flux regeneration: 1 every 3 completed ticks while a unit lives
        if t % 3 == 0:
            for tm in self.teams:
                if tm.living():
                    if tm.flux >= FLUX_CAP:
                        tm.stats["flux_wasted"] += 1
                    tm.flux = min(FLUX_CAP, tm.flux + 1)
        # 9. deaths, drops, revival, elimination
        for uid in alive_start:
            u = byid[uid]
            if u.alive:
                continue
            c = taken.get(uid, Counter())
            if u.team is None:
                self.hunters.remove(u)
                continue
            tm = self.teams[u.team]
            tm.player_deaths += 1
            adj = [e for e in self._all_units() if e.id != uid and (e.alive or e.id in alive_start) and e.team != u.team and dist(e.pos, u.pos) == 1]
            ally = next((a for a in tm.units if a.id != uid and a.alive), None)
            cause = max(c, key=c.get) if c else "UNKNOWN"
            ev = {"tick": t, "type": "DEATH", "unit": uid, "team": u.team, "kind": u.kind, "pos": list(u.pos), "cause": cause,
                  "sources": dict(c), "killers": sorted(str(x) for x in attackers_of.get(uid, [])), "adjacent_enemies": len(adj),
                  "flux": trace[u.team]["flux"], "ally_dist": None if ally is None else dist(ally.pos, u.pos),
                  "defended": defended_amount.get(uid, 0), "in_pulse": any(u.pos in g["tiles"] for g in pulses),
                  "outside_zone": radius is not None and center_dist(u.pos) > radius}
            self.events.append(ev)
            trace[u.team]["events"].append(f"DIED ({cause}) at {u.pos}")
            if c.get("ATTACK") or c.get("HUNTER"):
                self.drops[u.pos] = self.drops.get(u.pos, 0) + 2
        for tm in self.teams:
            dead_now = [u for u in tm.units if not u.alive and u.id in alive_start]
            if tm.charge and dead_now:
                pick = sorted(dead_now, key=lambda u: u.kind != "STRIDER")[0]
                tm.charge = False
                tm.queue.append({"unit": pick, "due": t + 4, "tries": 0})
        for tm in self.teams:
            if not tm.eliminated and not tm.living() and not tm.queue and not tm.charge:
                tm.elim_tick = t
                self.events.append({"tick": t, "type": "ELIMINATED", "team": tm.id})
                for r in self.relays:
                    if r["owner"] == tm.id:
                        r["owner"], r["counter"] = None, 0
        for tm in self.teams:
            for tid_u in trace.get(tm.id, {}).get("units", []):
                u = byid[tid_u["id"]]
                tid_u["end_pos"], tid_u["end_hp"] = list(u.pos), u.hp
            if tm.id in trace:
                trace[tm.id]["flux_end"] = tm.flux
                for uid, c in taken.items():
                    if byid[uid].team == tm.id and sum(c.values()):
                        trace[tm.id]["events"].append(f"{byid[uid].kind[0]}{uid} took {dict(c)}")
        self.trace[t] = trace
        self._record_frame(t, pulses, fx)
        active = [tm for tm in self.teams if not tm.eliminated]
        if len(active) <= 1 or t >= self.arena.max_ticks:
            self.finished = True

    # ------------------------------------------------------------- results
    def ranking(self):
        """Return [(position_start, [team ids], tournament_points_each)] best first. ASSUMPTION: ties share points."""
        def key(tm):
            if not tm.eliminated:
                return (0, -tm.points, -sum(u.hp for u in tm.living()), tm.player_deaths)
            return (1, -tm.elim_tick, -tm.points, 0)
        order = sorted(self.teams, key=key)
        groups, i = [], 0
        while i < 4:
            j = i
            while j + 1 < 4 and key(order[j + 1]) == key(order[i]):
                j += 1
            groups.append((i, [t.id for t in order[i:j + 1]], sum(PLACE_POINTS[i:j + 1]) / (j - i + 1)))
            i = j + 1
        return groups

    def _record_frame(self, t, pulses, fx=None):
        fx = fx or {}
        units = [{"id": u.id, "team_id": u.team, "kind": u.kind, "position": {"x": u.x, "y": u.y}, "hp": u.hp, "alive": True, "immune": u.immune(t)}
                 for u in self._all_units() if u.alive]
        self.frames.append({
            "tick": t, "units": units,
            "teams": [{"id": tm.id, "name": tm.name, "flux": tm.flux, "objective_points": tm.points} for tm in self.teams],
            "relays": [{"id": r["id"], "position": {"x": r["pos"][0], "y": r["pos"][1]}, "owner_team_id": r["owner"]} for r in self.relays],
            "wells": [{"id": w["id"], "position": {"x": w["pos"][0], "y": w["pos"][1]}, "charged": w["charged"]} for w in self.wells],
            "pulses": [{"center": {"x": g["center"][0], "y": g["center"][1]}} for g in pulses],
            "seals": [{"positions": [{"x": p[0], "y": p[1]} for p in g["tiles"]]} for g in self._active(t, "SEAL")],
            # extras for the lab's animation page (ignored by the kit viewer)
            "attacks": fx.get("attacks", []), "defends": fx.get("defends", []), "harvests": fx.get("harvests", []),
            "zone_radius": self.zone_radius(t),
            "warnings": [{"kind": g["kind"], "starts": g["starts_at_tick"], "tiles": [list(p) for p in g["tiles"]], "relay_id": g["relay_id"]}
                         for g in self.telegraphs if g["starts_at_tick"] > t],
            "corrupt": [g["relay_id"] for g in self._active(t, "CORRUPT")],
            "drops": [[p[0], p[1], v] for p, v in self.drops.items()],
        })

    def replay(self):
        a = self.arena
        body = {"schema_version": 8, "match_id": self.match_id,
                "map": {"width": W, "height": H, "walls": [{"x": x, "y": y} for x, y in sorted(a.walls)],
                        "wells": [{"id": w["id"], "position": {"x": w["pos"][0], "y": w["pos"][1]}} for w in self.wells],
                        "relays": [{"id": r["id"], "position": {"x": r["pos"][0], "y": r["pos"][1]}} for r in self.relays]},
                "frames": self.frames}
        body["final_state_hash"] = hashlib.sha256(json.dumps(self.frames[-1] if self.frames else {}, sort_keys=True).encode()).hexdigest()
        return body


def _fmt(a):
    k = a.get("action")
    if k == "MOVE":
        return f"MOVE {a.get('direction')}{a.get('steps')}"
    if k == "ATTACK":
        return f"ATTACK->{a.get('target_unit_id')}"
    if k == "CAPTURE":
        return f"CAPTURE r{a.get('relay_id')}"
    return str(k)
