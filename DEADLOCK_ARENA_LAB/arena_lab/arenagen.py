"""Generate 4-fold rotationally symmetric arenas (every team gets the same layout)."""
from __future__ import annotations

import random

from engine import Arena, ArenaError, DIRS, rot90


def orbit(p):
    out = [p]
    for _ in range(3):
        out.append(rot90(out[-1]))
    return out


def generate(seed=1, walls=16, name=None):
    rng = random.Random(seed)
    for _ in range(200):
        strider, bulwark = (1, 1), (2, 2)
        relay, wells = (6, 5), [(3, 8), (8, 7)]
        spawns = {t: {"strider": orbit(strider)[t], "bulwark": orbit(bulwark)[t]} for t in range(4)}
        relays = orbit(relay)
        well_cells = [c for w in wells for c in orbit(w)]
        reserved = set(relays) | set(well_cells)
        for p in list(reserved) + [s for t in spawns.values() for s in t.values()]:
            reserved.add(p)
            reserved.update((p[0] + dx, p[1] + dy) for dx, dy in DIRS.values())
        wall_cells = set()
        tries = 0
        while len(wall_cells) < walls * 4 and tries < 500:
            tries += 1
            p = (rng.randint(0, 9), rng.randint(0, 9))
            orb = orbit(p)
            if any(c in reserved or c in wall_cells for c in orb):
                continue
            wall_cells.update(orb)
        data = {
            "name": name or f"generated-{seed}",
            "walls": [list(p) for p in sorted(wall_cells)],
            "relays": [list(p) for p in relays],
            "wells": [list(p) for p in well_cells],
            "spawns": {str(t): {k: list(v) for k, v in s.items()} for t, s in spawns.items()},
            "warden": {"enabled": True, "pulse": [10, 7, 14], "seal": [18, 15, 28], "corrupt": [28, 20, 36], "hunt": [32, 28, 48], "max_hunters": 4},
        }
        try:
            arena = Arena(data)
        except ArenaError:
            seed += 1000
            rng = random.Random(seed)
            continue
        data = {"name": data["name"], "grid": arena.to_grid(), "warden": data["warden"],
                "_legend": "# wall, R relay, W flux well, . floor, 0-3 Strider spawn of team, a-d Bulwark spawn of team 0-3"}
        return data
    raise ArenaError("could not generate a connected arena")
