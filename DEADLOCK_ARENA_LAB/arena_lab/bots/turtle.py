"""Defensive opponent: grabs the nearest relay, camps next to it, defends and attacks only what touches it."""
from collections import deque
from agent_sdk import ActionBundle, Direction, TerrainKind, UnitAction, UnitKind, run
from rusher import step_toward

_last_def = {}


def decide(state):
    acts, flux = [], state.team.flux
    relays = sorted(state.relays, key=lambda r: r.id)
    for i, u in enumerate(sorted((u for u in state.team.units if u.hp > 0), key=lambda u: u.id)):
        adj = [e for e in state.visible_enemies if e.hp > 0 and not e.immune and abs(e.x - u.x) + abs(e.y - u.y) == 1]
        if adj and flux >= 2 and not u.immune:
            acts.append(UnitAction.attack(u.id, min(adj, key=lambda e: (e.hp, e.id)).id))
            flux -= 2
            continue
        if adj and flux >= 1 and _last_def.get(u.id) != state.tick - 1:
            _last_def[u.id] = state.tick
            acts.append(UnitAction.defend(u.id))
            flux -= 1
            continue
        mine = [r for r in relays if r.owner_team_id == state.team.id]
        target = relays[(state.team.id + i) % len(relays)] if relays else None
        if target is None:
            acts.append(UnitAction.wait(u.id))
            continue
        if abs(target.x - u.x) + abs(target.y - u.y) == 1:
            if target.owner_team_id != state.team.id and flux >= 1:
                acts.append(UnitAction.capture(u.id, target.id))
                flux -= 1
            else:
                well = next((w for w in state.wells if w.charged and (w.position.x, w.position.y) == (u.x, u.y)), None)
                acts.append(UnitAction.harvest(u.id) if well and flux < 14 else UnitAction.wait(u.id))
            continue
        acts.append(step_toward(state, u, (target.x, target.y)) or UnitAction.wait(u.id))
    return ActionBundle(acts)


if __name__ == "__main__":
    run(decide)
