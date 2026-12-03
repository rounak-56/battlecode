"""DEADLOCK '26 agent: starter safety core + role play, focus fire, relay guarding.

Search covers at most 400 board cells. Hidden positions and enemy orders are
unknown: conservative routing and threat estimates cannot guarantee survival.
"""
from heapq import heappop, heappush
from agent_sdk import ActionBundle, Direction, TelegraphKind, TerrainKind, UnitAction, UnitKind, run

OFFSETS = ((0, -1, Direction.N), (1, 0, Direction.E), (0, 1, Direction.S), (-1, 0, Direction.W))
_last_defend = {}
_match = None
_last_tick = 0


def _distance(a, b):
    return abs(a[0] - b[0]) + abs(a[1] - b[1])


def _point(unit):
    return unit.x, unit.y


def _center_distance(state, p):
    return min(_distance(p, _point(c)) for c in state.phase_four.safe_zone_center_tiles) if state.phase_four else 0


def _radius(state):
    phase = state.phase_four
    if phase is None:
        return 40
    step = phase.next_contraction
    return min(phase.safe_radius, step.safe_radius) if step and state.tick >= step.warning_at_tick else phase.safe_radius


def _hazards(state):
    seals, danger, pulse = set(), set(), set()
    for warning in state.warden_telegraphs:
        tiles = {_point(p) for p in warning.tiles}
        # The observation tick is the tick being decided, not the previous tick.
        if warning.kind == TelegraphKind.SEAL and warning.starts_at_tick <= state.tick <= warning.ends_after_tick:
            seals.update(tiles)
        if warning.kind in (TelegraphKind.PULSE, TelegraphKind.HUNT) and state.tick <= warning.ends_after_tick and warning.starts_at_tick <= state.tick + 1:
            danger.update(tiles)
        if warning.kind == TelegraphKind.PULSE and warning.starts_at_tick <= state.tick <= warning.ends_after_tick:
            pulse.update(tiles)
    return seals, danger, pulse


def _blocked(state, unit, seals, reserved):
    result = set(seals) | reserved
    result.update(_point(t) for t in state.terrain if t.kind in (TerrainKind.WALL, TerrainKind.CONTROL_RELAY))
    result.update(_point(r) for r in state.relays)
    result.update(_point(u) for u in (*state.team.units, *state.visible_enemies) if u.hp > 0 and u.id != unit.id)
    return result


def _route(state, unit, goals, blocked, danger):
    """Shortest weighted route in legal MOVE actions, including straight dashes.

    PULSE affects endpoints after movement; it is not an impassable wall.
    Occupancy is conservative: even allies that may move still block a tile.
    """
    origin = _point(unit)
    queue = [(0, origin[1], origin[0])]
    costs, first = {origin: 0}, {origin: None}
    while queue:
        cost, y, x = heappop(queue)
        if cost != costs[(x, y)]:
            continue
        for dx, dy, direction in OFFSETS:
            traversed = []
            for steps in range(1, 3 if unit.kind == UnitKind.STRIDER else 2):
                p = x + dx * steps, y + dy * steps
                if not (0 <= p[0] < 20 and 0 <= p[1] < 20) or p in blocked:
                    break
                traversed.append(p)
                extra = 10 + (40 if p in danger else 0)
                if state.phase_four and _center_distance(state, p) > state.phase_four.safe_radius:
                    extra += 20
                candidate = cost + extra
                if candidate < costs.get(p, 10**9):
                    costs[p] = candidate
                    first[p] = (direction, steps, tuple(traversed)) if (x, y) == origin else first[(x, y)]
                    heappush(queue, (candidate, p[1], p[0]))
    choices = [(rank, costs[p], _center_distance(state, p), p[1], p[0], p)
               for rank, p in goals if p in costs and p not in blocked and p not in danger]
    if not choices:
        return None
    return first[min(choices)[-1]]


def _adjacent(state, unit):
    return sorted((e for e in state.visible_enemies if e.hp > 0 and not e.immune and _distance(_point(unit), _point(e)) == 1), key=lambda e: (e.hp, e.id))


def _damage(unit):
    return 2 if unit.kind == UnitKind.BULWARK else 1


def _incoming(state, unit):
    if unit.immune:
        return 0
    enemies = _adjacent(state, unit)
    damage = sum(_damage(e) for e in enemies)
    teams = [e.team_id for e in enemies if e.team_id is not None]
    return damage + sum(teams.count(t) >= 2 for t in set(teams))


def _capture_ok(state, unit, relay):
    # For a neutral relay, contested can be true just because WE are adjacent.
    # Consult the public flag in context, then check visible opposing players.
    rival = any(e.hp > 0 and e.team_id is not None and e.team_id != state.team.id and _distance(_point(e), _point(relay)) <= 1 for e in state.visible_enemies)
    friendly_adjacent = any(u.hp > 0 and _distance(_point(u), _point(relay)) <= 1 for u in state.team.units)
    # A remote public contest with no adjacent ally is another team's presence.
    # Defer that acquisition route, then reconsider on the next observation.
    remote_contest = relay.contested and not friendly_adjacent
    return relay.owner_team_id != state.team.id and not unit.immune and not rival and not remote_contest


def _threat_near(state, unit, radius=3):
    return [e for e in state.visible_enemies if e.hp > 0 and e.kind != UnitKind.HUNTER and _distance(_point(unit), _point(e)) <= radius]


def _goals(state, unit, flux, claimed, focus=()):
    goals = []
    for relay in state.relays:
        if relay.id in claimed or not _capture_ok(state, unit, relay):
            continue
        for dx, dy, _ in OFFSETS:
            goals.append((0 if relay.owner_team_id is None else 1, (relay.x + dx, relay.y + dy)))
    if flux < 14:
        goals.extend((2 if flux >= 2 else -1, _point(w.position)) for w in state.wells if w.charged)
    # Hunt only when healthy; the fragile Strider never chases alone.
    healthy = unit.hp > (3 if unit.kind == UnitKind.STRIDER else 4)
    allies = [u for u in state.team.units if u.hp > 0 and u.id != unit.id]
    chase_ok = healthy and (unit.kind == UnitKind.BULWARK or bool(allies))
    if not unit.immune and chase_ok:
        for enemy in state.visible_enemies:
            if enemy.hp > 0 and not enemy.immune and enemy.kind != UnitKind.HUNTER:
                rank = 3 if enemy.id in focus or unit.kind == UnitKind.BULWARK else 4
                goals.extend((rank, (enemy.x + dx, enemy.y + dy)) for dx, dy, _ in OFFSETS)
    # Bulwark guards an owned relay: enemy adjacency pauses our scoring.
    if unit.kind == UnitKind.BULWARK:
        for relay in state.relays:
            if relay.owner_team_id == state.team.id:
                goals.extend((5, (relay.x + dx, relay.y + dy)) for dx, dy, _ in OFFSETS)
    return [(rank, p) for rank, p in goals if 0 <= p[0] < 20 and 0 <= p[1] < 20 and _center_distance(state, p) <= _radius(state)]


def _decide_unit(state, unit, flux, seals, danger, pulse, reserved, claimed, harvested_flux, focus=()):
    position = _point(unit)
    blocked = _blocked(state, unit, seals, reserved)
    incoming = _incoming(state, unit)
    can_defend = not unit.immune and flux >= 1 and _last_defend.get(unit.id) != state.tick - 1
    current_hazard = 0 if unit.immune else (2 if position in pulse else 0) + (state.phase_four.hazard_damage if state.phase_four and _center_distance(state, position) > state.phase_four.safe_radius else 0)
    emergency = position in danger or _center_distance(state, position) > _radius(state)
    # Combat precedes movement: moving cannot save a unit already facing a
    # lethal adjacent hit that a legal DEFEND would absorb.
    if can_defend and incoming >= unit.hp and incoming - 2 < unit.hp:
        return UnitAction.defend(unit.id), 1, (), None
    if emergency:
        goals = [(0, (x, y)) for y in range(20) for x in range(20) if _center_distance(state, (x, y)) <= _radius(state)]
        move = _route(state, unit, goals, blocked, danger)
        if move and move[2][-1] not in danger:
            return UnitAction.move(unit.id, move[0], move[1]), 0, move[2], None
        if can_defend and incoming + current_hazard > 0:
            return UnitAction.defend(unit.id), 1, (), None
    enemies = _adjacent(state, unit)
    # Low HP, combined threats, or insufficient attack Flux favor protection.
    if can_defend and incoming + current_hazard > 0 and (unit.hp <= incoming + current_hazard + 1 or incoming >= 3 or flux < 2):
        return UnitAction.defend(unit.id), 1, (), None
    if not unit.immune and enemies and flux >= 2:
        # Focus fire: allies hitting one target gain +1 combined damage.
        pick = next((e for e in enemies if e.id in focus), enemies[0])
        return UnitAction.attack(unit.id, pick.id), 2, (), pick.id
    if not emergency:
        for relay in sorted(state.relays, key=lambda r: r.id):
            reserve = any(_incoming(state, u) >= u.hp for u in state.team.units if u.id != unit.id and u.hp > 0)
            # Keep 2 Flux spare for defence/attack when a threat is close.
            tight = flux <= 2 and bool(_threat_near(state, unit))
            if relay.id not in claimed and _capture_ok(state, unit, relay) and _distance(position, _point(relay)) == 1 and flux >= 1 and not tight and not (flux == 1 and (unit.hp <= 2 or reserve)):
                return UnitAction.capture(unit.id, relay.id), 1, (), relay.id
        if flux + harvested_flux < 14 and any(w.charged and _point(w.position) == position for w in state.wells):
            return UnitAction.harvest(unit.id), 0, (), None
        move = _route(state, unit, _goals(state, unit, flux, claimed, focus), blocked, danger)
        if move:
            return UnitAction.move(unit.id, move[0], move[1]), 0, move[2], None
        # Idle with spare Flux and nothing in sight: widen vision (1 Flux).
        if unit.kind == UnitKind.STRIDER and flux >= 8 and not state.visible_enemies and state.tick % 4 == 0:
            return UnitAction.scan(unit.id), 1, (), None
    return UnitAction.wait(unit.id), 0, (), None


def decide(state):
    global _match, _last_tick
    identity = state.match_id, state.team.id
    if _match != identity or state.tick < _last_tick:
        _last_defend.clear()
    _match, _last_tick = identity, state.tick
    seals, danger, pulse = _hazards(state)
    # Preserve scarce Flux for the most vulnerable unit; IDs break all ties.
    units = sorted((u for u in state.team.units if u.hp > 0), key=lambda u: (0 if _incoming(state, u) >= u.hp and not u.immune else 1,
        0 if _point(u) in danger or _center_distance(state, _point(u)) > _radius(state) else 1, u.id))[:2]
    actions, priority, reserved, claimed = [], [], set(), set()
    flux = state.team.flux  # Do not credit a harvest before reservation.
    harvested_flux = 0
    # Focus target = enemy adjacent to the most allies, then lowest HP.
    adj = {}
    for u in units:
        for e in _adjacent(state, u):
            adj.setdefault(e.id, [e, 0])[1] += 1
    focus = tuple(i for i, (e, n) in sorted(adj.items(), key=lambda kv: (-kv[1][1], kv[1][0].hp, kv[0])) if n >= 2)[:1]
    for unit in units:
        action, cost, moved, relay = _decide_unit(state, unit, flux, seals, danger, pulse, reserved, claimed, harvested_flux, focus)
        actions.append(action)
        priority.append(unit.id)
        flux -= cost
        reserved.update(moved)
        if relay is not None and action.kind.value == "CAPTURE":
            claimed.add(relay)
        if action.kind.value == "HARVEST":
            harvested_flux += min(3, 14 - flux - harvested_flux)
        if action.kind.value == "DEFEND":
            _last_defend[unit.id] = state.tick
    return ActionBundle(actions, priority)


if __name__ == "__main__":
    run(decide)
