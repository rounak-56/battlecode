"""Battlecode Relay Arena — V12 universal adaptive tactical agent.

Base: V9 survival and tactical logic, with V2-style joint action coordination.
Adds observation-based enemy movement tracking/prediction and a tiny fixed-weight
neural candidate scorer. The neural scorer is an inference prototype, not yet
trained on exported tournament replay labels.

Base: deepseek.py, which the supplied source identifies as the best prior
tournament baseline. V9 retains its relay, combat, pathfinding, and memory
logic while adding graded next-tick risk awareness and a small scarce-flux
penalty. These are heuristic changes, not a guarantee of winning every match.

Merged improvements:
  * Wall-aware threat zones (from agentV4): replaces manhattan approximations
    in expected_threat/pressure with a proper straight-line BFS reachability
    map per enemy. Fixes OUTNUMBERED / LOST_DUEL / KILLED_BY_HUNTER and
    DIED_TO_PULSE assessments.
  * Hunter trade policy (from agentV6): hunters chase, so fleeing sustains
    pressure. When a hunter is adjacent and killable, attack at full value
    with a kill bonus; only flee from hunters we cannot kill.
  * Strider-vs-Bulwark positional caution (from agentV4): striders stay out
    of bulwark reach.
  * Regroup attraction (from agentV4): avoid DIED_SPLIT when the partner is
    far away under pressure.
  * LOST_DUEL guard (from agentV6): wounded units don't walk alone into a
    losing 1v1; skips engagement attraction unless an ally is close enough
    to help.
  * Anti-oscillation ring buffer (from agentV6): 3-tick position history plus
    direction-reversal penalty fixes the OSCILLATING problem (was 4/8 matches).
  * Defend-on-cooldown attack logic (from agentV4): when DEFEND is unavailable
    and the unit cannot escape, trade blows instead of a futile retreat.
  * Flux-cap spending bonus (from agentV4/V6): CAPTURE and ATTACK get +8
    when flux >= 12, reducing FLUX_WASTED.

Generalization policy:
  * Reads walls, relays, wells, safe-zone and telegraphs from each observation.
  * Contains no arena IDs, spawn coordinates, fixed relay routes, or learned
    map-specific lookup tables.
  * Uses soft team cohesion rather than a hard split ban, so it can still
    contest different objectives when the map and threat state permit it.

Never raises: an empty bundle is a legal WAIT.
"""
from __future__ import annotations

import os
from heapq import heappop, heappush

from agent_sdk import (
    ActionBundle,
    Direction,
    TelegraphKind,
    TerrainKind,
    UnitAction,
    UnitKind,
    run,
)

BOARD = 20
INF = 10**9
DIRS = ((0, -1, Direction.N), (1, 0, Direction.E), (0, 1, Direction.S), (-1, 0, Direction.W))
MAX_FLUX = 14
RELAY_CUTOFF = 140
BLIND_SCAN_TICKS = 8
SCAN_MIN_FLUX = 5
SCAN_COOLDOWN_TICKS = 5
SEEN_MEMORY_TICKS = 15

# Tiny deterministic neural scorer. This is an inference-only prototype with
# fixed, hand-initialized weights; it is NOT trained on tournament replays yet.
NN_HIDDEN = 8

# Anti-oscillation constants (agentV6)
HYSTERESIS_PREV = 20.0
HYSTERESIS_RECENT = 25.0
HYSTERESIS_REVERSE = 12.0
RECENT_HISTORY = 3

_OPPOSITE = {"N": "S", "S": "N", "E": "W", "W": "E"}


def _pt(obj):
    return (obj.x, obj.y)


def _manhattan(a, b):
    return abs(a[0] - b[0]) + abs(a[1] - b[1])


def _damage(kind):
    return 2 if kind is UnitKind.BULWARK else 1


def _max_steps(kind):
    return 2 if kind is UnitKind.STRIDER else 1


def _ray_direction(p, dest):
    """Direction string of a pure axis move p -> dest, or None if diagonal."""
    dx = dest[0] - p[0]
    dy = dest[1] - p[1]
    if dx and not dy:
        return "E" if dx > 0 else "W"
    if dy and not dx:
        return "S" if dy > 0 else "N"
    return None


class World:
    """Parsed observation plus fast lookup structures for one decision."""

    __slots__ = (
        "obs", "tick", "team_id", "flux", "units", "unit_by_id", "enemies",
        "enemy_by_id", "relays", "wells", "well_at", "static", "seals",
        "pulse", "danger", "next_seals", "phase", "radius", "current_radius",
        "centers", "enemy_positions", "ally_positions", "seen", "reach_cache",
    )

    def __init__(self, obs, seen_enemies):
        self.obs = obs
        self.tick = obs.tick
        self.team_id = obs.team.id
        self.flux = max(0, obs.team.flux)
        self.units = [u for u in obs.team.units if u.hp > 0]
        self.unit_by_id = {u.id: u for u in self.units}
        self.enemies = [e for e in obs.visible_enemies if e.hp > 0 and e.team_id != self.team_id]
        self.enemy_by_id = {e.id: e for e in self.enemies}
        self.relays = {r.id: r for r in obs.relays}
        self.wells = {w.id: w for w in obs.wells}
        self.well_at = {_pt(w.position): w for w in obs.wells}

        blocked = set()
        for t in obs.terrain:
            if t.kind in (TerrainKind.WALL, TerrainKind.CONTROL_RELAY):
                blocked.add((t.x, t.y))
        for r in obs.relays:
            blocked.add((r.x, r.y))
        self.static = blocked

        seals, pulse, danger, next_seals = set(), set(), set(), set()
        for warning in obs.warden_telegraphs:
            tiles = {_pt(tile) for tile in warning.tiles}
            if warning.kind is TelegraphKind.SEAL:
                if warning.starts_at_tick <= self.tick <= warning.ends_after_tick:
                    seals |= tiles
                elif warning.starts_at_tick == self.tick + 1:
                    next_seals |= tiles
            elif warning.kind is TelegraphKind.PULSE:
                if warning.starts_at_tick <= self.tick <= warning.ends_after_tick:
                    pulse |= tiles
                if self.tick <= warning.ends_after_tick and warning.starts_at_tick <= self.tick + 1:
                    danger |= tiles
            elif warning.kind is TelegraphKind.HUNT:
                if self.tick <= warning.ends_after_tick and warning.starts_at_tick <= self.tick + 1:
                    danger |= tiles
        self.seals = seals
        self.pulse = pulse
        self.danger = danger
        self.next_seals = next_seals

        self.phase = obs.phase_four
        if self.phase is None:
            self.radius = 40
            self.current_radius = 40
            self.centers = ()
        else:
            self.current_radius = self.phase.safe_radius
            self.centers = tuple(_pt(c) for c in self.phase.safe_zone_center_tiles)
            radius = self.phase.safe_radius
            step = self.phase.next_contraction
            if step is not None and self.tick >= step.warning_at_tick:
                radius = min(radius, step.safe_radius)
            self.radius = radius

        self.enemy_positions = {(e.x, e.y) for e in self.enemies}
        self.ally_positions = {(u.x, u.y) for u in self.units}
        self.seen = seen_enemies
        self.reach_cache = {}

    # -- geometry -------------------------------------------------------
    def in_bounds(self, p):
        return 0 <= p[0] < BOARD and 0 <= p[1] < BOARD

    def center_distance(self, p):
        if not self.centers:
            return 0
        return min(_manhattan(p, c) for c in self.centers)

    def inside_radius(self, p, radius):
        if not self.centers:
            return True
        return self.center_distance(p) <= radius

    def inside_current(self, p):
        return self.inside_radius(p, self.current_radius)

    def inside_effective(self, p):
        return self.inside_radius(p, self.radius)

    def free_for(self, p, unit, include_ally=True):
        if not self.in_bounds(p) or p in self.static or p in self.seals or p in self.enemy_positions:
            return False
        if include_ally and p in self.ally_positions and p != _pt(unit):
            return False
        return True

    # -- threats --------------------------------------------------------
    def adjacent_enemies(self, unit):
        p = _pt(unit)
        return [e for e in self.enemies if not e.immune and _manhattan(p, _pt(e)) == 1]

    def incoming_damage(self, unit):
        if unit.immune:
            return 0
        teams, total = [], 0
        for e in self.adjacent_enemies(unit):
            total += _damage(e.kind)
            if e.team_id is not None:
                teams.append(e.team_id)
        for t in set(teams):
            if teams.count(t) >= 2:
                total += 1
        return total

    def hazard_at(self, unit, p):
        if unit.immune:
            return 0
        damage = 0
        if self.phase is not None and not self.inside_current(p):
            damage += max(0, self.phase.hazard_damage)
        if p in self.pulse:
            damage += 2
        return damage

    def threat_zone(self, e):
        """Tiles an enemy can attack next tick: wall-aware straight-line BFS
        over its legal one-tick moves, then one tile of melee reach."""
        zone = self.reach_cache.get(e.id)
        if zone is not None:
            return zone
        start = _pt(e)
        stand = {start}
        for dx, dy, _direction in DIRS:
            for k in range(1, _max_steps(e.kind) + 1):
                q = (start[0] + dx * k, start[1] + dy * k)
                if not self.in_bounds(q) or q in self.static or q in self.seals:
                    break
                stand.add(q)
        zone = set()
        for sx, sy in stand:
            for dx, dy, _direction in DIRS:
                zone.add((sx + dx, sy + dy))
        self.reach_cache[e.id] = zone
        return zone

    def threatens(self, e, p):
        if _manhattan(p, _pt(e)) > 1 + _max_steps(e.kind):
            return False
        return p in self.threat_zone(e)

    def expected_threat(self, p):
        total = 0
        for e in self.enemies:
            if e.immune:
                continue
            if self.threatens(e, p):
                total += _damage(e.kind)
        return total

    def pressure(self, p):
        """Damage that could reach ``p`` by next tick if the unit stays put."""
        total, teams = 0, []
        for e in self.enemies:
            if e.immune:
                continue
            if self.threatens(e, p):
                total += _damage(e.kind)
                if e.team_id is not None:
                    teams.append(e.team_id)
        for team_id in set(teams):
            if teams.count(team_id) >= 2:
                total += 1
        return total

    def relay_enemy_adjacent(self, relay):
        p = (relay.x, relay.y)
        for e in self.enemies:
            if e.team_id is not None and _manhattan(p, _pt(e)) == 1:
                return True
        return False

    def friendly_adjacent_to(self, p):
        return any(_manhattan(p, _pt(u)) == 1 for u in self.units)

    def defend_on_cooldown(self, unit, last_defend):
        if last_defend.get(unit.id) == self.tick - 1:
            return True
        for name in ("defend_cooldown", "defense_cooldown", "defence_cooldown"):
            value = getattr(unit, name, None)
            if isinstance(value, (int, float)) and not isinstance(value, bool) and value > 0:
                return True
        for name in ("last_defend_tick", "last_defended_tick"):
            value = getattr(unit, name, None)
            if isinstance(value, int) and not isinstance(value, bool) and value == self.tick - 1:
                return True
        if getattr(unit, "can_defend", True) is False:
            return True
        return False

    def can_defend(self, unit, last_defend):
        return (
            not unit.immune
            and self.flux >= 1
            and not self.defend_on_cooldown(unit, last_defend)
        )


# ---------------------------------------------------------------------------
# Movement graph
# ---------------------------------------------------------------------------
def _legal_moves(world, unit):
    """Yield (direction, steps, destination) legal straight-line MOVE actions."""
    x, y = _pt(unit)
    for dx, dy, direction in DIRS:
        for steps in range(1, _max_steps(unit.kind) + 1):
            dest = (x + dx * steps, y + dy * steps)
            # A two-tile Strider move may not pass through a wall, relay,
            # seal, enemy, or allied unit. Checking only the destination
            # allowed illegal jumps across blocked intermediate tiles.
            path_clear = True
            for k in range(1, steps + 1):
                tile = (x + dx * k, y + dy * k)
                if not world.free_for(tile, unit):
                    path_clear = False
                    break
            if not path_clear:
                break
            yield direction, steps, dest


def _potential(world, unit, goals):
    """Reverse Dijkstra: minimum MOVE actions from every cell to any goal."""
    goals = {g for g in goals if world.free_for(g, unit)}
    if not goals:
        return {}
    dist = {g: 0 for g in goals}
    heap = [(0, g[0], g[1]) for g in goals]
    heap.sort()
    steps_max = _max_steps(unit.kind)
    while heap:
        cost, x, y = heappop(heap)
        if cost != dist.get((x, y)):
            continue
        for dx, dy, _direction in DIRS:
            for steps in range(1, steps_max + 1):
                px, py = x - dx * steps, y - dy * steps
                p = (px, py)
                if not world.in_bounds(p):
                    break
                if not world.free_for(p, unit):
                    break
                ok = True
                for k in range(1, steps):
                    if not world.free_for((px + dx * k, py + dy * k), unit):
                        ok = False
                        break
                if not ok:
                    break
                nxt = cost + 1
                if nxt < dist.get(p, INF):
                    dist[p] = nxt
                    heappush(heap, (nxt, px, py))
    return dist


def _adjacent_free(world, unit, x, y):
    goals = []
    for dx, dy, _direction in DIRS:
        p = (x + dx, y + dy)
        if world.in_bounds(p) and world.free_for(p, unit):
            goals.append(p)
    return goals


# ---------------------------------------------------------------------------
# Persistent team memory
# ---------------------------------------------------------------------------
_MEM = {
    "match": None,
    "last_tick": -1,
    "last_defend": {},
    "prev_ids": set(),
    "seen": {},
    "last_seen_enemy_tick": -1,
    "last_scan_tick": -100,
    # Anti-oscillation (agentV6)
    "prev_pos": {},
    "cur_pos": {},
    "recent_pos": {},        # unit_id -> [(tick, (x, y)), ...] ring buffer
    "last_move_dir": {},     # unit_id -> (direction_str, tick)
    "enemy_hist": {},        # enemy_id -> [(tick, x, y), ...]
}


def _reset_memory(identity):
    _MEM["match"] = identity
    _MEM["last_tick"] = -1
    _MEM["last_defend"] = {}
    _MEM["prev_ids"] = set()
    _MEM["seen"] = {}
    _MEM["last_seen_enemy_tick"] = -1
    _MEM["last_scan_tick"] = -100
    _MEM["prev_pos"] = {}
    _MEM["cur_pos"] = {}
    _MEM["recent_pos"] = {}
    _MEM["last_move_dir"] = {}
    _MEM["enemy_hist"] = {}


def _update_memory(world):
    tick = world.tick
    if world.enemies:
        _MEM["last_seen_enemy_tick"] = tick
    for e in world.enemies:
        _MEM["seen"][e.id] = (tick, e.x, e.y, e.kind, e.hp)
        hist = _MEM["enemy_hist"].setdefault(e.id, [])
        if not hist or hist[-1][0] != tick:
            hist.append((tick, e.x, e.y))
        else:
            hist[-1] = (tick, e.x, e.y)
        del hist[:-3]
    cutoff = tick - SEEN_MEMORY_TICKS
    _MEM["enemy_hist"] = {
        k: h for k, h in _MEM["enemy_hist"].items()
        if h and h[-1][0] >= tick - 4
    }
    if _MEM["seen"]:
        _MEM["seen"] = {k: v for k, v in _MEM["seen"].items() if v[0] >= cutoff}
    live = {u.id for u in world.units}
    for dead in _MEM["prev_ids"] - live:
        _MEM["last_defend"].pop(dead, None)
        _MEM["prev_pos"].pop(dead, None)
        _MEM["cur_pos"].pop(dead, None)
        _MEM["recent_pos"].pop(dead, None)
        _MEM["last_move_dir"].pop(dead, None)
    _MEM["prev_ids"] = live
    for u in world.units:
        here = _pt(u)
        last = _MEM["cur_pos"].get(u.id)
        if last is not None and last != here:
            _MEM["prev_pos"][u.id] = last
        _MEM["cur_pos"][u.id] = here
        ring = _MEM["recent_pos"].setdefault(u.id, [])
        ring.append((tick, here))
        while len(ring) > RECENT_HISTORY:
            ring.pop(0)


# ---------------------------------------------------------------------------
# SCAN policy (conservative: only the Strider, only when truly blind)
# ---------------------------------------------------------------------------
def _scan_worthwhile(world, unit):
    if unit.kind is not UnitKind.STRIDER:
        return False
    if world.flux < SCAN_MIN_FLUX:
        return False
    if world.enemies:
        return False
    if world.tick - _MEM["last_seen_enemy_tick"] < BLIND_SCAN_TICKS:
        return False
    if world.tick - _MEM["last_scan_tick"] < SCAN_COOLDOWN_TICKS:
        return False
    p = _pt(unit)
    for relay in world.relays.values():
        if relay.owner_team_id != world.team_id and _manhattan(p, (relay.x, relay.y)) == 1:
            return False
    well = world.well_at.get(p)
    if well is not None and well.charged and world.flux < 12:
        return False
    if world.phase is not None and not world.inside_effective(p):
        return False
    return True


# ---------------------------------------------------------------------------
# Utility scoring
# ---------------------------------------------------------------------------
def _relay_capture_value(world, relay, unit, other):
    if relay.owner_team_id == world.team_id:
        return 0
    if world.tick >= RELAY_CUTOFF and not world.inside_effective((relay.x, relay.y)):
        return 0
    value = 78.0
    if relay.owner_team_id is None:
        value += 28.0
    else:
        value += 16.0 + min(28.0, relay.uncontested_owner_ticks * 2.2)
    if relay.corrupted:
        value -= 14.0
    if world.relay_enemy_adjacent(relay):
        value *= 0.15
    elif relay.contested and not world.friendly_adjacent_to((relay.x, relay.y)):
        if _manhattan(_pt(unit), (relay.x, relay.y)) > 2:
            return 0
        value *= 0.45
    if other is not None:
        my_d = _manhattan(_pt(unit), (relay.x, relay.y))
        their_d = _manhattan(_pt(other), (relay.x, relay.y))
        if their_d + 2 < my_d:
            value *= 0.55
    if world.phase is not None and world.tick >= 121 and not world.inside_effective((relay.x, relay.y)):
        value *= 0.55
    return value


def _relay_defend_value(world, relay, unit):
    p = (relay.x, relay.y)
    if relay.owner_team_id != world.team_id:
        return 0
    if not (relay.contested or world.relay_enemy_adjacent(relay)):
        return 0
    if world.tick >= RELAY_CUTOFF and not world.inside_effective(p):
        return 0
    distance = _manhattan(_pt(unit), p)
    if distance > 5:
        return 0
    return max(10.0, 46.0 - 4.0 * distance)


def _well_value(world, well, unit, other):
    if not well.charged:
        return 0
    if world.flux >= 13:
        return 0
    p = _pt(well.position)
    if world.tick >= RELAY_CUTOFF and not world.inside_effective(p):
        return 0
    need = world.flux
    value = 34.0 if need < 8 else (22.0 if need < 11 else 10.0)
    if other is not None:
        my_d = _manhattan(_pt(unit), p)
        their_d = _manhattan(_pt(other), p)
        if their_d + 2 < my_d:
            value *= 0.6
    return value


def _safe_attraction(world, unit):
    if world.phase is None:
        return 0.0, []
    p = _pt(unit)
    goals = []
    limit = 40 if world.radius >= 40 else world.radius
    for y in range(BOARD):
        for x in range(BOARD):
            q = (x, y)
            if world.center_distance(q) <= limit and world.free_for(q, unit):
                goals.append(q)
    if not goals:
        return 0.0, []
    if not world.inside_effective(p):
        return 900.0, goals
    if world.tick >= 151:
        return 260.0, goals
    if world.tick >= 141:
        return 180.0, goals
    if world.tick >= 131:
        return 120.0, goals
    if world.tick >= 126:
        return 70.0, goals
    if world.tick >= 121:
        return 35.0, goals
    return 0.0, []


def _engage_value(world, unit, enemy):
    if enemy.immune:
        return 0
    damage = _damage(unit.kind)
    kill = enemy.hp <= damage
    value = 10.0 * damage + (34.0 if kill else 0.0)
    value += 4.0 * _damage(enemy.kind)
    if enemy.kind is UnitKind.HUNTER:
        value *= 0.5
    if world.tick >= 141:
        value *= 0.7
    return value


def _build_attractions(world, unit, other):
    attractions = []
    for relay in world.relays.values():
        value = _relay_capture_value(world, relay, unit, other)
        if value > 0:
            goals = _adjacent_free(world, unit, relay.x, relay.y)
            if goals:
                attractions.append((value, goals, "capture"))
        if relay.owner_team_id == world.team_id:
            value = _relay_defend_value(world, relay, unit)
            if value > 0:
                goals = _adjacent_free(world, unit, relay.x, relay.y)
                if goals:
                    attractions.append((value, goals, "defend"))
    for well in world.wells.values():
        value = _well_value(world, well, unit, other)
        if value > 0:
            p = _pt(well.position)
            if world.free_for(p, unit):
                attractions.append((value, [p], "harvest"))
    safe_value, safe_goals = _safe_attraction(world, unit)
    if safe_value > 0 and safe_goals:
        attractions.append((safe_value, safe_goals, "safe"))
    for enemy in world.enemies:
        value = _engage_value(world, unit, enemy)
        if value > 0:
            # LOST_DUEL guard (agentV6): don't walk alone into a losing 1v1.
            ally_close = other is not None and _manhattan(_pt(other), _pt(enemy)) <= 3
            if not ally_close:
                if unit.hp <= 3:
                    continue
                if unit.kind is UnitKind.STRIDER and enemy.kind is UnitKind.BULWARK and unit.hp <= 4:
                    continue
            # Focus fire: converge on the enemy the partner is already hitting.
            if other is not None and _manhattan(_pt(other), _pt(enemy)) == 1:
                value *= 1.5
                if enemy.hp <= _damage(unit.kind) + _damage(other.kind):
                    value += 15.0
            goals = _adjacent_free(world, unit, enemy.x, enemy.y)
            if goals:
                attractions.append((value, goals, "engage"))
    if other is not None:
        gap = _manhattan(_pt(unit), _pt(other))
        if unit.kind is UnitKind.BULWARK and gap <= 4:
            goals = _adjacent_free(world, unit, other.x, other.y)
            if goals:
                attractions.append((14.0, goals, "protect"))
        elif gap > 8 and world.enemies and world.tick < RELAY_CUTOFF:
            # Avoid DIED_SPLIT: regroup when enemies are around and the partner
            # is under pressure.
            if world.pressure(_pt(other)) > 0 or world.pressure(_pt(unit)) > 0:
                goals = _adjacent_free(world, unit, other.x, other.y)
                if goals:
                    attractions.append((24.0, goals, "regroup"))
    return attractions


def _stay_penalty(world, unit):
    p = _pt(unit)
    penalty = 0.0
    damage = world.hazard_at(unit, p)
    if damage:
        penalty -= damage * 28.0
    if world.phase is not None and not world.inside_effective(p):
        penalty -= 180.0
    if p in world.danger:
        penalty -= 180.0
    if p in world.next_seals:
        penalty -= 40.0
    return penalty


def _oscillation_penalty(world, unit, dest):
    """Anti-oscillation (agentV6): suppress bouncing between two tiles."""
    penalty = 0.0
    p = _pt(unit)
    here_has_hazard = world.hazard_at(unit, p) > 0

    prev = _MEM["prev_pos"].get(unit.id)
    if prev is not None and dest == prev and not here_has_hazard:
        penalty -= HYSTERESIS_PREV

    ring = _MEM["recent_pos"].get(unit.id, [])
    if not here_has_hazard and len(ring) >= 2:
        for tick_r, pos_r in ring[:-1]:
            if world.tick - tick_r <= 2 and dest == pos_r:
                penalty -= HYSTERESIS_RECENT
                break

    last_move = _MEM["last_move_dir"].get(unit.id)
    if last_move is not None and not here_has_hazard:
        last_dir, last_tick = last_move
        if world.tick - last_tick <= 2:
            cur_dir = _ray_direction(p, dest)
            if cur_dir is not None and _OPPOSITE.get(last_dir) == cur_dir:
                penalty -= HYSTERESIS_REVERSE

    return penalty


def _move_score(world, unit, dest, attr_pots):
    p = _pt(unit)
    scores = []
    for value, kind, pot in attr_pots:
        d = pot.get(dest)
        if d is not None and d < INF:
            scores.append(value / (1.0 + 0.55 * d))
    scores.sort(reverse=True)
    score = scores[0] if scores else 0.0
    for extra in scores[1:3]:
        score += 0.2 * extra

    if dest in world.danger:
        score -= 190.0
    if dest in world.pulse:
        score -= 150.0
    if dest in world.next_seals:
        score -= 55.0
    if world.phase is not None:
        if not world.inside_effective(dest):
            score -= 150.0
        if not world.inside_effective(p) and world.inside_effective(dest):
            score += 230.0
    if world.hazard_at(unit, p) > 0 and world.hazard_at(unit, dest) == 0:
        score += 150.0

    # V9: reward moves that reduce realistic next-tick danger. The old
    # policy reacted only to low-HP units facing at least two damage, so a
    # healthy unit could drift into a losing position before it was urgent.
    here_pressure = world.pressure(p)
    dest_pressure = world.pressure(dest)
    if here_pressure > 0:
        if unit.hp <= 2:
            risk_weight = 20.0
        elif unit.hp <= 4:
            risk_weight = 12.0
        elif unit.hp <= 6:
            risk_weight = 8.0
        else:
            risk_weight = 4.0
        score += risk_weight * (here_pressure - dest_pressure)

    for enemy in world.enemies:
        d = _manhattan(dest, _pt(enemy))
        if d == 1:
            score -= 30.0 + (22.0 if unit.hp <= 3 else 0.0)
            if enemy.kind is UnitKind.BULWARK:
                score -= 8.0
            if enemy.immune:
                score += 10.0
        elif d == 2:
            score -= 7.0
            if unit.hp <= 3 and enemy.kind is UnitKind.BULWARK:
                score -= 12.0
        elif d == 3 and enemy.kind is UnitKind.STRIDER:
            score -= 2.0
        # Strider vs Bulwark (agentV4): stay out of the heavies' reach.
        if (
            unit.kind is UnitKind.STRIDER and enemy.kind is UnitKind.BULWARK
            and not enemy.immune and d >= 2 and world.threatens(enemy, dest)
        ):
            score -= 6.0 + (8.0 if unit.hp <= 3 else 0.0)
        # Hunter handling (agentV6): attack killable hunters, flee healthy ones.
        if enemy.kind is UnitKind.HUNTER and not enemy.immune:
            can_kill = world.flux >= 2 and _damage(unit.kind) >= enemy.hp
            if d <= 1:
                if can_kill:
                    score += 5.0
                else:
                    score -= 30.0
            elif d == 2:
                score -= 10.0

    # Stale-threat memory: avoid loitering where enemies were recently seen.
    for stamp, x, y, kind, hp in world.seen.values():
        if world.tick - stamp > 3:
            continue
        d = _manhattan(dest, (x, y))
        if d == 0:
            score -= 10.0
        elif d == 1:
            score -= 5.0

    if world.flux >= 1:
        for relay in world.relays.values():
            if relay.owner_team_id != world.team_id and _manhattan(dest, (relay.x, relay.y)) == 1:
                score += 21.0
                break
    well = world.well_at.get(dest)
    if well is not None and well.charged and world.flux < 12:
        score += 8.0

    if world.phase is not None and world.tick >= 121:
        pull = 1.8 if world.tick >= 131 else 0.7
        score += max(0.0, 10.0 - world.center_distance(dest)) * pull

    # Anti-oscillation (agentV6): stronger than V5's -4.
    score += _oscillation_penalty(world, unit, dest)

    score += 0.001 * (-dest[0] - dest[1])
    return score


def _defend_score(world, unit):
    """DEFEND blocks 2 damage for 1 flux. Prefer it only when it really helps."""
    if unit.immune:
        return -1000.0
    incoming = world.incoming_damage(unit)
    hazard = world.hazard_at(unit, _pt(unit))
    total = incoming + hazard
    if total <= 0:
        return -20.0
    blocked = min(2, total)
    net = total - blocked
    hp_after = unit.hp - net
    score = blocked * 16.0

    if hp_after <= 0:
        # Defending cannot save us — prefer an attack trade or a futile retreat.
        score -= 40.0
    elif unit.hp <= 3:
        score += 18.0
    elif total == 1:
        # 1 hp saved for 1 flux is rarely worthwhile if we can flee instead.
        score -= 14.0

    if total >= unit.hp and hp_after > 0:
        score += 500.0

    return score + 0.8 * _stay_penalty(world, unit)


def _harvest_score(world, unit):
    well = world.well_at.get(_pt(unit))
    if well is None or not well.charged:
        return -1000.0
    gain = min(3, MAX_FLUX - world.flux)
    if gain <= 0:
        return -1000.0
    score = gain * (13.0 if world.flux < 8 else 8.0)
    score += _stay_penalty(world, unit)
    pressure = world.pressure(_pt(unit))
    if unit.hp <= 4 and pressure >= 2:
        score -= 12.0 * pressure
    return score


def _capture_score(world, unit, relay):
    if unit.immune or world.flux < 1:
        return -1000.0
    if relay.owner_team_id == world.team_id:
        return -1000.0
    if world.tick >= RELAY_CUTOFF and not world.inside_effective((relay.x, relay.y)):
        return -1000.0
    if world.flux == 1 and (unit.hp <= 2 or world.expected_threat(_pt(unit)) > 0):
        return -1000.0
    if world.relay_enemy_adjacent(relay):
        return -1000.0
    value = 70.0
    if relay.owner_team_id is None:
        value += 26.0
    else:
        value += 14.0 + min(26.0, relay.uncontested_owner_ticks * 2.1)
    if relay.corrupted:
        value -= 16.0
    if relay.contested and not world.friendly_adjacent_to((relay.x, relay.y)):
        value -= 16.0
    incoming = world.incoming_damage(unit)
    if incoming >= unit.hp:
        if world.can_defend(unit, _MEM["last_defend"]):
            value -= 70.0
        else:
            value *= 0.1
    if world.flux == 1 and incoming > 0:
        value -= 14.0
    if world.phase is not None and world.tick >= 121 and not world.inside_effective((relay.x, relay.y)):
        value *= 0.5
    pressure = world.pressure(_pt(unit))
    if unit.hp <= 4 and pressure >= 2:
        value -= 10.0 * pressure
    if world.flux >= 12:
        value += 8.0  # spend before income is lost to the Flux cap
    return value + _stay_penalty(world, unit)


def _attack_score(world, unit, enemy):
    if unit.immune or world.flux < 2 or enemy.immune:
        return -1000.0
    p = _pt(unit)
    damage = _damage(unit.kind)
    kill = enemy.hp <= damage
    value = 14.0 * damage + (55.0 if kill else 0.0) + 5.0 * _damage(enemy.kind)

    # Hunter trade (agentV6): no discount. Hunters chase, so trading is better
    # than fleeing — and a kill removes future pressure entirely.
    if enemy.kind is UnitKind.HUNTER and kill:
        value += 20.0

    if world.tick >= 141:
        value *= 0.75

    incoming = world.incoming_damage(unit)
    if incoming >= unit.hp:
        if world.can_defend(unit, _MEM["last_defend"]):
            value -= 110.0
        else:
            value -= 20.0
    elif unit.hp - incoming <= 2:
        value -= 22.0

    pressure = world.pressure(p)
    stay = _stay_penalty(world, unit)
    if world.defend_on_cooldown(unit, _MEM["last_defend"]) and stay == 0:
        # DEFEND is locked. Fight back only when it is not suicidal to stay:
        # a kill, surviving the exchange, or no real escape square.
        incoming_now = world.incoming_damage(unit)
        survives = unit.hp - incoming_now >= 2
        escape = any(
            world.pressure(dest) == 0 and world.hazard_at(unit, dest) == 0
            and dest not in world.danger
            for _d, _s, dest in _legal_moves(world, unit)
        )
        if kill or survives or not escape:
            return max(value, 14.0 * damage) + 90.0

    if unit.hp <= 4 and pressure >= 2:
        value -= 12.0 * pressure
        if pressure >= unit.hp:
            value -= 40.0
    if world.flux >= 12:
        value += 8.0
    return value + stay


class Candidate:
    __slots__ = ("action", "cost", "score", "dest", "target", "relay")

    def __init__(self, action, cost, score, dest=None, target=None, relay=None):
        self.action = action
        self.cost = cost
        self.score = score
        self.dest = dest
        self.target = target
        self.relay = relay


def _predict_enemy_positions(world):
    """Predict one-tick enemy destinations from successive visible sightings.

    This is inference from observed positions only; it cannot see hidden moves
    or an opponent's private action plan.
    """
    predictions = []
    for enemy_id, hist in _MEM.get("enemy_hist", {}).items():
        if not hist:
            continue
        stamp, x, y = hist[-1]
        age = world.tick - stamp
        if age > 2:
            continue
        dx = dy = 0
        if len(hist) >= 2:
            t0, x0, y0 = hist[-2]
            dt = max(1, stamp - t0)
            if dt <= 2:
                dx = max(-2, min(2, round((x - x0) / dt)))
                dy = max(-2, min(2, round((y - y0) / dt)))
                # Keep only axis-aligned movement, matching legal movement.
                if dx and dy:
                    if abs(dx) >= abs(dy):
                        dy = 0
                    else:
                        dx = 0
        # If no reliable velocity, retain the last known tile.
        # Prediction is intentionally one legal movement horizon only.
        # If the observed velocity points through a wall/seal, fall back to
        # the last seen tile rather than inventing an impossible trajectory.
        q = (max(0, min(BOARD - 1, x + dx)), max(0, min(BOARD - 1, y + dy)))
        if q in world.static or q in world.seals:
            q = (x, y)
        predictions.append((enemy_id, q, age))
    return predictions


def _nn_candidate_delta(world, unit, other, candidate, predictions):
    """Small feed-forward scorer over legal candidate features.

    Fixed weights are conservative and deliberately contribute only a small
    adjustment to the established V9 utility score. Trainable replacement can
    be added later once replay labels/features are exported.
    """
    action = candidate.action.kind.value
    p = _pt(unit)
    nearest = min((_manhattan(p, _pt(e)) for e in world.enemies), default=12)
    predicted_near = min((_manhattan(candidate.dest or p, q) for _, q, age in predictions
                          if age <= 1), default=12)
    ally_gap = _manhattan(candidate.dest or p, _pt(other)) if other is not None else 0
    pressure = world.pressure(candidate.dest or p)
    zone_bad = 1.0 if world.phase is not None and not world.inside_effective(candidate.dest or p) else 0.0

    # Normalized input features.
    x = [
        max(-1.0, min(1.0, candidate.score / 100.0)),
        min(1.0, unit.hp / 15.0),
        min(1.0, pressure / 4.0),
        min(1.0, nearest / 10.0),
        min(1.0, predicted_near / 10.0),
        min(1.0, ally_gap / 12.0),
        zone_bad,
        min(1.0, world.flux / MAX_FLUX),
    ]
    # 8x8 ReLU hidden layer, fixed deterministic weights.
    W = (
        (0.55, 0.25, -0.35, 0.10, -0.25, -0.10, -0.55, 0.10),
        (0.20, 0.10, -0.20, 0.35, -0.25, -0.10, -0.40, 0.15),
        (0.15, 0.15, 0.10, -0.10, 0.05, -0.25, 0.10, 0.30),
        (0.10, 0.05, -0.15, 0.20, 0.25, -0.20, -0.35, 0.05),
        (0.30, 0.10, -0.25, 0.15, -0.30, 0.05, -0.45, 0.10),
        (0.05, 0.20, -0.10, 0.10, 0.10, 0.30, 0.05, 0.15),
        (0.10, 0.10, 0.05, -0.10, 0.10, -0.15, 0.15, 0.20),
        (0.25, 0.05, -0.20, 0.10, -0.20, -0.05, -0.30, 0.25),
    )
    b = (0.05, 0.0, 0.0, 0.0, 0.05, 0.0, 0.0, 0.0)
    h = [max(0.0, sum(wi * xi for wi, xi in zip(row, x)) + bi)
         for row, bi in zip(W, b)]
    out = (0.8*h[0] - 0.6*h[1] + 0.45*h[2] - 0.5*h[3]
           - 0.65*h[4] + 0.25*h[5] - 0.7*h[6] + 0.2*h[7])

    # Action-specific tiny priors. Existing V9 utility remains dominant.
    if action == "MOVE" and predicted_near <= 1:
        out -= 0.8
    elif action == "ATTACK" and candidate.target is not None:
        enemy = world.enemy_by_id.get(candidate.target)
        if enemy is not None and enemy.hp <= _damage(unit.kind):
            out += 0.7
    elif action == "CAPTURE" and world.flux >= 10:
        out += 0.25
    return max(-1.0, min(1.0, out))


def _candidates(world, unit, other, attr_pots):
    result = []
    p = _pt(unit)

    wait_score = _stay_penalty(world, unit)
    pressure = world.pressure(p)
    if unit.hp <= 4 and pressure >= 2:
        wait_score -= 12.0 * pressure
    result.append(Candidate(UnitAction.wait(unit.id), 0, wait_score))

    if world.can_defend(unit, _MEM["last_defend"]):
        result.append(Candidate(UnitAction.defend(unit.id), 1, _defend_score(world, unit)))

    well = world.well_at.get(p)
    if well is not None and well.charged:
        result.append(Candidate(UnitAction.harvest(unit.id), 0, _harvest_score(world, unit)))

    if not unit.immune and world.flux >= 1:
        for relay in world.relays.values():
            if _manhattan(p, (relay.x, relay.y)) == 1 and relay.owner_team_id != world.team_id:
                score = _capture_score(world, unit, relay)
                if score > -900.0:
                    result.append(Candidate(UnitAction.capture(unit.id, relay.id), 1, score, relay=relay.id))

    if not unit.immune and world.flux >= 2:
        for enemy in world.enemies:
            if _manhattan(p, _pt(enemy)) == 1:
                score = _attack_score(world, unit, enemy)
                if score > -900.0:
                    result.append(Candidate(UnitAction.attack(unit.id, enemy.id), 2, score, target=enemy.id))

    if _scan_worthwhile(world, unit):
        result.append(Candidate(UnitAction.scan(unit.id), 1, 15.0))

    for direction, steps, dest in _legal_moves(world, unit):
        score = _move_score(world, unit, dest, attr_pots)
        result.append(Candidate(UnitAction.move(unit.id, direction, steps), 0, score, dest=dest))

    # Opponent movement prediction: penalize moving into likely next-tick
    # enemy positions and immediate melee reach, with uncertainty decay.
    predictions = _predict_enemy_positions(world)
    for candidate in result:
        target_pos = candidate.dest if candidate.dest is not None else p
        for enemy_id, predicted, age in predictions:
            d = _manhattan(target_pos, predicted)
            if d == 0:
                candidate.score -= 7.0 if age == 0 else 3.5
            elif d == 1:
                candidate.score -= 3.0 if age == 0 else 1.5
        candidate.score += _nn_candidate_delta(world, unit, other, candidate, predictions)
    return result


def _pair_strategy_delta(world, first, second, a, b):
    """General map-independent pair coordination.

    Keeps a pressured unit from being abandoned, while allowing the pair to
    split toward different relays when both routes are reasonably safe.
    No arena coordinates or arena identifiers are embedded here.
    """
    p1 = a.dest if a.dest is not None else _pt(first)
    p2 = b.dest if b.dest is not None else _pt(second)
    gap_now = _manhattan(_pt(first), _pt(second))
    gap_next = _manhattan(p1, p2)
    delta = 0.0

    # Soft tether: separation is acceptable for independent captures, but
    # dangerous when it leaves a wounded/pressured unit isolated.
    pressure1 = world.pressure(p1)
    pressure2 = world.pressure(p2)
    vulnerable1 = first.hp <= 5 or pressure1 > 0
    vulnerable2 = second.hp <= 5 or pressure2 > 0
    if gap_next > 8 and (vulnerable1 or vulnerable2):
        delta -= min(55.0, 7.0 * (gap_next - 8))
    if gap_next > gap_now and gap_now > 6 and (vulnerable1 or vulnerable2):
        delta -= 8.0 + 2.0 * (gap_next - gap_now)
    if gap_next <= 6 and gap_now > 8:
        delta += 10.0

    # Avoid wasting both units on the same relay approach. Distinct relay
    # coverage is rewarded, using the currently observed map geometry.
    relays = [r for r in world.relays.values() if r.owner_team_id != world.team_id
              and (world.tick < RELAY_CUTOFF or world.inside_effective((r.x, r.y)))]
    if relays and a.action.kind.value == "MOVE" and b.action.kind.value == "MOVE":
        def nearest_relay(p):
            return min(relays, key=lambda r: _manhattan(p, (r.x, r.y)))
        r1, r2 = nearest_relay(p1), nearest_relay(p2)
        d1 = _manhattan(p1, (r1.x, r1.y))
        d2 = _manhattan(p2, (r2.x, r2.y))
        if r1.id == r2.id and d1 <= 3 and d2 <= 3:
            delta -= 13.0
        elif r1.id != r2.id and d1 <= 4 and d2 <= 4:
            delta += 8.0

    # Don't let both units harvest the same low-value resource turn after turn.
    if a.action.kind.value == "HARVEST" and b.action.kind.value == "HARVEST":
        delta -= 8.0
    return delta


def _pick(world, units, candidates):
    """Choose the highest-scoring affordable combination for both units."""
    flux = world.flux
    if not units:
        return []
    if len(units) == 1:
        unit = units[0]
        options = [c for c in candidates[unit.id] if c.cost <= flux]
        if not options:
            options = [Candidate(UnitAction.wait(unit.id), 0, 0.0)]
        return [max(options, key=lambda c: c.score)]

    first, second = units
    best_score = -INF
    best_pair = None
    for a in candidates[first.id]:
        for b in candidates[second.id]:
            if a.cost + b.cost > flux:
                continue
            if a.dest is not None and b.dest is not None:
                if a.dest == b.dest:
                    continue
                if a.dest == _pt(second) and b.dest == _pt(first):
                    continue
            if a.relay is not None and a.relay == b.relay:
                continue
            score = a.score + b.score
            score += _pair_strategy_delta(world, first, second, a, b)
            # Preserve scarce flux for a lethal defense or high-value strike.
            # This is deliberately modest; urgent captures/kills still win.
            spent = a.cost + b.cost
            if flux <= 3:
                score -= 3.0 * spent
            elif flux <= 6:
                score -= 1.25 * spent
            if a.target is not None and a.target == b.target:
                # V2/V9 joint action coordination: focus-fire a shared target.
                score += 24.0
                damage = _damage(first.kind) + _damage(second.kind) + 1
                target = world.enemy_by_id.get(a.target)
                if target is not None and target.hp <= damage:
                    if _damage(first.kind) < target.hp and _damage(second.kind) < target.hp:
                        score += 50.0
            kinds = (a.action.kind.value, b.action.kind.value)
            if ("DEFEND" in kinds and "ATTACK" in kinds) or ("DEFEND" in kinds and "CAPTURE" in kinds):
                score += 6.0
            if kinds.count("HARVEST") == 2:
                first_gain = min(3, MAX_FLUX - flux)
                second_gain = min(3, MAX_FLUX - flux - first_gain)
                if second_gain <= 1:
                    score -= 18.0
            if flux - (a.cost + b.cost) == 0 and not ({"ATTACK", "DEFEND"} & set(kinds)):
                if any(world.incoming_damage(u) > 0 for u in units):
                    score -= 10.0
            if score > best_score:
                best_score = score
                best_pair = (a, b)
    if best_pair is None:
        return [Candidate(UnitAction.wait(u.id), 0, 0.0) for u in units]
    return list(best_pair)


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------
def _decide(state):
    identity = (state.match_id, state.team.id)
    if _MEM["match"] != identity or state.tick < _MEM["last_tick"]:
        _reset_memory(identity)
    _MEM["last_tick"] = state.tick

    world = World(state, _MEM["seen"])
    _update_memory(world)
    units = sorted(world.units, key=lambda u: (u.kind is UnitKind.BULWARK, u.id))[:2]
    if not units:
        return ActionBundle()

    candidates = {}
    for unit in units:
        partner = next((u for u in units if u.id != unit.id), None)
        attractions = _build_attractions(world, unit, partner)
        attr_pots = []
        for value, goals, kind in attractions:
            pot = _potential(world, unit, goals)
            if pot:
                attr_pots.append((value, kind, pot))
        candidates[unit.id] = _candidates(world, unit, partner, attr_pots)

    chosen = _pick(world, units, candidates)
    actions = tuple(c.action for c in chosen)
    priority = tuple(c.action.unit_id for c in sorted(chosen, key=lambda c: c.score, reverse=True))

    for c in chosen:
        kind = c.action.kind.value
        if kind == "DEFEND":
            _MEM["last_defend"][c.action.unit_id] = state.tick
        elif kind == "SCAN":
            _MEM["last_scan_tick"] = state.tick
        elif kind == "MOVE":
            cur_pos = _MEM["cur_pos"].get(c.action.unit_id)
            if cur_pos is not None and c.dest is not None:
                d_str = _ray_direction(cur_pos, c.dest)
                if d_str is not None:
                    _MEM["last_move_dir"][c.action.unit_id] = (d_str, state.tick)

    return ActionBundle(actions, priority)


def decide(state):
    """SDK entry point. Never raise: an empty bundle is a legal WAIT."""
    try:
        return _decide(state)
    except Exception:
        if os.environ.get("ARENA_STRICT"):
            raise
        return ActionBundle()


if __name__ == "__main__":
    run(decide)