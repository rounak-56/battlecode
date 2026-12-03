"""Aggressive opponent: both units walk straight at the nearest visible enemy (else the centre) and attack."""
from collections import deque
from agent_sdk import ActionBundle, Direction, TerrainKind, UnitAction, UnitKind, run

D = ((0, -1, Direction.N), (1, 0, Direction.E), (0, 1, Direction.S), (-1, 0, Direction.W))


def step_toward(state, unit, goal):
    block = {(t.x, t.y) for t in state.terrain if t.kind in (TerrainKind.WALL, TerrainKind.CONTROL_RELAY)}
    block |= {(u.x, u.y) for u in (*state.team.units, *state.visible_enemies) if u.id != unit.id and u.hp > 0}
    start, seen, q = (unit.x, unit.y), {(unit.x, unit.y): None}, deque([(unit.x, unit.y)])
    while q:
        cur = q.popleft()
        if cur == goal or abs(cur[0] - goal[0]) + abs(cur[1] - goal[1]) == 1:
            goal = cur
            break
        for dx, dy, d in D:
            n = (cur[0] + dx, cur[1] + dy)
            if 0 <= n[0] < 20 and 0 <= n[1] < 20 and n not in block and n not in seen:
                seen[n] = (cur, d)
                q.append(n)
    if goal not in seen or goal == start:
        return None
    path = []
    while seen[goal] is not None:
        prev, d = seen[goal]
        path.append(d)
        goal = prev
    path.reverse()
    first = path[0]
    steps = 1
    if unit.kind == UnitKind.STRIDER and len(path) > 1 and path[1] == first:
        steps = 2
    return UnitAction.move(unit.id, first, steps)


def decide(state):
    acts, flux = [], state.team.flux
    for u in sorted((u for u in state.team.units if u.hp > 0), key=lambda u: u.kind != UnitKind.STRIDER):
        adj = [e for e in state.visible_enemies if e.hp > 0 and not e.immune and abs(e.x - u.x) + abs(e.y - u.y) == 1]
        if adj and flux >= 2 and not u.immune:
            acts.append(UnitAction.attack(u.id, min(adj, key=lambda e: (e.hp, e.id)).id))
            flux -= 2
            continue
        foes = [e for e in state.visible_enemies if e.hp > 0 and e.team_id is not None]
        goal = min(((e.x, e.y) for e in foes), key=lambda p: abs(p[0] - u.x) + abs(p[1] - u.y), default=(9, 9))
        mv = step_toward(state, u, goal)
        acts.append(mv or UnitAction.wait(u.id))
    return ActionBundle(acts)


if __name__ == "__main__":
    run(decide)
