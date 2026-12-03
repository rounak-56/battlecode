# DEADLOCK '26 arena lab

Run your `agent.py` against other agents on any arena JSON, many matches in parallel, and get a report of
**where and why your agent loses**. Needs only Python 3.12. No installs.

## Web page (upload agents + animations)
```sh
python3 lab.py serve          # opens http://127.0.0.1:8765
```
1. Upload your `.py` into Agent 1 (or pick built-ins for any row), choose an arena (bundled, "all", or upload your own arena JSON), press **Run matches**.
2. Results: leaderboard, ranked weaknesses, and every match. Click a match to watch it.
3. Player: play/pause/step (space, arrow keys), speed 0.5x-8x, slider. Shows attacks, damage numbers, DEFEND, immunity,
   announced (dashed) vs active (solid) PULSE/SEAL/HUNT, safe zone, Flux/points per team, an event log, and your agent's
   requested vs applied action every tick. Problem chips jump to the tick where it went wrong.
4. "Open a saved replay file" plays any replay JSON from a CLI run (`results/<run>/replays/*.json`).
Everything is also saved under `results/web/<id>/` (report, traces, replays, repro files).
The server only listens on 127.0.0.1. Uploaded agents run as local programs under your user, exactly like `lab.py run`: only upload code you trust.
The page uses no internet resources, so it works offline.

## Quick start
```sh
python3 lab.py run --agents my_agent.py starter rusher turtle --matches 32

# Hero-only mode is the default and the fast one: your agent plays every match, so nothing is
# spent on combinations of rivals. Exhaustive mode plays every unique 4-agent group instead.
python3 lab.py run --agents my_agent.py starter rusher turtle --mode hero --matches 200
python3 lab.py run --agents my_agent.py starter rusher turtle --mode exhaustive

# --engine inprocess calls your agent's decide() inside the worker instead of running four
# programs per match, so all your cores go into matches rather than into interpreter overhead.
# Replays are byte-identical (there is a test for it), but it enforces no timeout_ms and cannot
# kill a hung agent, so keep it for agents you wrote and re-check with the default subprocess
# engine before submitting anywhere real.
python3 lab.py run --agents my_agent.py rival1.py rival2.py rival3.py --engine inprocess
```
* First agent = **hero** (the one analysed). Others can be `.py` files, compiled executables (C++ agents), or built-ins: `starter idle rusher turtle`.
* Fewer than 4 agents are filled with `--fill` (default `starter`). More than 4 = a pool; 3 opponents are drawn per match.
* The hero rotates through all 4 spawn corners (use a multiple of 4 matches); arenas cycle every 4 matches.
* `--arena` takes files or folders (default `arenas/`). Output goes to `results/<timestamp>/`.

Open `results/<run>/summary.md` first. It contains: leaderboard, **ranked weakness table**, hero vs field stats,
placement by spawn corner / arena / opponent, and every bad match with tagged causes.

## Files in a results folder
| path | what |
|---|---|
| `summary.md`, `summary.json`, `matches.csv` | report, machine-readable data, one row per team per match |
| `replays/mXXX.json` | schema-8 replay for the kit's `viewer/index.html` (bad matches; `--save-replays all` for everything) |
| `traces/mXXX.txt` | tick-by-tick log of your units: position, HP, requested vs. actual action, damage taken |
| `repro/*.json` | the last observations before each death/problem: re-run your agent on them |
| `logs/` | stderr/stdout of each agent process (tracebacks show here) |

## Fix loop
1. `python3 lab.py run ...` -> read the top rows of the weakness table.
2. Open a bad match's `traces/*.txt` (and replay in the viewer) at the tagged tick.
3. Edit your agent, then `python3 lab.py repro results/<run>/repro --agent my_agent.py --board`.
   It prints `CHANGED` / `same` per decision, plus an ASCII board, so you see if the fix changes the failing situation.
4. Re-run the full batch with the same `--seed` and compare avg place / points. Use 32+ matches; fewer is noise.

## Arena JSON
Edit by hand (`python3 lab.py check-arena file.json` validates and prints it):
```json
{ "name": "mine",
  "grid": ["#...###.#...##.....#", "... 20 rows of 20 chars ..."],
  "warden": { "enabled": true, "pulse": [10,7,14], "seal": [18,15,28], "corrupt": [28,20,36], "hunt": [32,28,48], "max_hunters": 4 } }
```
Grid: `#` wall, `R` relay, `W` well, `.` floor, `0-3` Strider spawn of team N, `a-d` Bulwark spawn of team 0-3.
(Alternatively `walls`/`relays`/`wells` as `[[x,y],...]` and `spawns` as `{"0":{"strider":[x,y],"bulwark":[x,y]},...}`.)
Warden `[first_tick, min_gap, max_gap]` per warning type. Add `"scripted":[{"warn_tick":10,"kind":"PULSE","center":[5,5]}]`
for exact events, or `"enabled": false` to switch the Warden off. `python3 lab.py gen-arena --seed 9 --out arenas/x.json` makes random symmetric arenas.

## What the problem tags mean
See the table in `summary.md` (`PROTOCOL_OR_TIMEOUT` = a real match would be void, always fix first).
`impact` = matches with the tag x (avg place with tag - without); use it to choose what to fix first.

## Limits: read this
This is an **approximation** built from RULES.md and the rulebook, not the official judge.
Engine choices where the public rules are silent are marked `ASSUMPTION` in `engine.py`, notably:
* Warden behaviour (pulse aiming, Hunter AI, event frequency) is a guess; tune it in the arena JSON.
* The real map "Hollow Manor" is unknown; generated arenas are symmetric lookalikes.
* Relay scoring starts the tick after capture; death drops, revival spawn tiles, and tie handling are simplified.
* Observations only list living units; the exact real wire details may differ slightly.
Use it for **relative** comparisons (agent A vs agent B, before vs after a change), not absolute predictions.
Run `python3 tests/test_engine.py` to check the engine (22 tests; one validates replays with the kit viewer's own validator).

## Multi-agent tournament

From the project root, run `python3 arena_lab/tournament.py`. The default `--schedule exhaustive` checks every ordered four-agent lineup (`nP4`) across every arena and repetition. Use `--schedule rotate` for a smaller, explicitly non-exhaustive seat rotation (`4 * nC4`). Results identify the schedule and are local-simulator results, not official competition scores. Each agent runs as a local process under your user account; only use trusted code.


### Browser UI: two folders and Run

Run `python3 lab.py serve`, then choose the agent folder and arena folder in the browser and click **Run**. Agent helper files are preserved; the agent folder must include `agent.json` (with `entrypoint`) or an `agent.py`. The arena folder must contain valid `.json` files. The browser UI runs 8 matches by default. Only run trusted agent code because agents execute locally with your user permissions.


## Arena JSON compatibility and run feedback

The local Arena Lab accepts the native `grid` format and legacy uploaded maps
using `terrain` as the 20x20 character grid. `H` terrain markers are treated
as ordinary walkable floor by this local simulator (they are not simulated as
a separate game object).

Spawn data may be supplied as either:
- A team-keyed object: `{"0":{"strider":[x,y],"bulwark":[x,y]}}` (also accepts `scout`/`hero` as Strider aliases and `tank`/`heavy` as Bulwark aliases)
- A team-keyed pair: `{"team_0":[[sx,sy],[bx,by]]}`
- A list of team objects: `[{"team":0,"strider":[x,y],"bulwark":[x,y]}]`
- A flat list of unit objects: `[{"team":0,"unit":"strider","position":[x,y]}]`

Walls, relays and wells may be coordinate pairs or objects containing `x` and `y`. The `wells` field may also be named `flux_wells`.

The web server now returns readable JSON errors for unexpected arena/engine
exceptions instead of dropping the HTTP connection. The browser loading
overlay displays the returned error message.


### Compact spawn array formats

For compatibility with generated arena packs, `spawns` also accepts:
- Eight `[x, y]` coordinate pairs ordered team 0 Strider/Bulwark, team 1 Strider/Bulwark, team 2 Strider/Bulwark, team 3 Strider/Bulwark.
- Four nested pairs: `[[[t0_strider], [t0_bulwark]], ...]` in team order.
- Unit tuples: `[team, "strider", [x, y]]` or `[team, "bulwark", x, y]`.

The loader still validates that every team has exactly one Strider and one Bulwark
spawn and that all coordinates are in bounds and do not overlap map obstacles.

### If the browser still shows an old arena error

Stop any previously running Arena Lab server before starting this copy. On Linux, run:

```sh
fuser -k 8765/tcp 2>/dev/null || true
python3 lab.py serve
```

Then open `http://127.0.0.1:8765/api/version`. This build should report
`2026-11-01-crossfire-compat-2` and the path of the project directory actually
serving the UI. If the build ID or directory is different, the browser is talking
to an older server or another extracted project.
