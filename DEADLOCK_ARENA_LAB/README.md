# DEADLOCK '26 arena lab — setup and run guide

A local tournament harness for the DEADLOCK arena simulation: it plays your agent against other
agents and built-in bots over many matches, then tells you **exactly where your agent loses** —
tagged problems ranked by impact, replays of the bad matches, and recorded situations you can
re-feed after a fix to see whether the decision actually changed.

Pure standard-library Python. No `pip install`, no internet, no GPU, no account. Runs offline.

---

## 1. Requirements

| | |
|---|---|
| Python | 3.12 or newer (the bundled SDK targets 3.12; everything here also runs on 3.13) |
| Dependencies | none — standard library only |
| Disk | ~2 MB of code; results are ~360 KB per replayed match |
| Cores | more is better; the harness is CPU-bound and parallelises by match |

Check yourself:

```sh
python3 --version
python3 -c "import sys; print(sys.executable)"
```

## 2. Unpack and verify

```sh
unzip DEADLOCK_ARENA_LAB.zip
cd DEADLOCK_ARENA_LAB/arena_lab
python3 -m pytest -q tests        # 51 passed, 1 skipped
```

If the tests pass, the install is good. Everything below is run from `arena_lab/`.

What is in the folder:

| path | what it is |
|---|---|
| `engine.py` | the simulation: 20×20 grid, 4 teams × 2 units, Warden HUNTERs, relay scoring, ends at ≤1 team alive or tick 160 |
| `runner.py` | runs real agent **programs** over the NDJSON protocol (faithful: enforces `--timeout-ms`, kills hung agents) |
| `inprocess.py` | same matches, `decide()` called inside the worker (faster, no timeout enforcement) |
| `schedules.py` | builds the match list for both modes, shared by the CLI and the web server |
| `lab.py` | the command line |
| `server.py` + `web/index.html` | the dashboard: upload agents, run tournaments, watch animated replays |
| `analyze.py` | diagnostics, tagging, reports, repro files |
| `arenas/` | 26 arena JSONs |
| `bots/` | the built-in reference agents: `starter`, `rusher`, `turtle`, `idle` |
| `sdk/agent_sdk.py` | the protocol your agent talks to |
| `my_agent.py` | a working reference agent — copy it to start your own |
| `../colab/` | Google Colab notebook + `../to_colab.sh` driver (Colab is *slower* than your laptop here — 2 vCPUs) |

## 3. Your first run

```sh
python3 lab.py run --agents my_agent.py starter rusher turtle --matches 64 --engine inprocess
```

You will get a live per-match line, then a leaderboard, then the weakness table:

```
WHERE THE HERO IS WEAK (fix top rows first):
  DIED_SPLIT            18 matches ( 31%)  avg place 3.10 vs 1.82 without   units separated, no mutual support
```

Output goes to `results/<timestamp>/` (or the folder you pass with `--out`):

| file | contents |
|---|---|
| `summary.md` | the whole report: leaderboard, weakness ranking, worst matches |
| `replays/*.json` | one replay per flagged match (all matches with `--save-replays all`) |
| `traces/*.txt` | tick-by-tick text trace of those matches |
| `repro/*.json` | the last observations before each failure — this is what step 5 re-runs |
| `logs/` | each agent process' stderr (tracebacks land here in subprocess mode) |

Watch a replay: `python3 lab.py serve --port 8765`, then "Open a saved replay file".

## 4. The two knobs that change what you run

**Mode** — `--mode hero` (default) puts your hero in *every* match and draws 3 opponents from the
rest of the field. `--mode exhaustive` plays every unique 4-agent combination instead: complete,
but `C(n,4) × arenas × reps` matches — 5 agents over 26 arenas is 2,750 matches.

**Engine** — `--engine subprocess` (default) starts 4 real agent programs per match and speaks the
protocol over pipes; it enforces `--timeout-ms` and can kill a runaway agent, which is what the real
host does. `--engine inprocess` imports your agent once per worker and calls `decide()` directly:
replays are **byte-identical** (there is a test for it) and throughput is ~1.6× at matched workers,
~2.7× when you also use all your cores, because a subprocess match wants 4 interpreters per match.

```
                        1 match     3 workers      8 workers
subprocess (faithful)   1.03 s      1.70 /s        2.14 /s
inprocess (fast)        0.97 s      2.15 /s        3.47 /s
```

Use `inprocess` for sweeps of agents you wrote. Use `subprocess` for the pre-submission check.
`inprocess` refuses a field with the same file on two seats (they would share one module's globals).

`--jobs` defaults sensibly per engine: half your cores capped at 4 for subprocess, all cores for
inprocess. Override with `--jobs N`.

## 5. The fix loop (this is the point of the tool)

```sh
python3 lab.py run --mode hero --engine inprocess --matches 240 --seed 7 --out results/run-A ...
# read results/run-A/summary.md, fix the top-ranked problem in your agent, then:
python3 lab.py repro results/run-A/repro --agent my_agent.py --board
```

`repro` feeds the *recorded failing observations* back to your agent and prints, per tick:

```
  t041 CHANGED  now: 0:MOVE N2, 1:ATTACK->5   | was: 0:WAIT, 1:ATTACK->7
```

so you see whether the fix changed the decision that lost the match — before spending another
240-match run finding out. Re-run with the **same `--seed`** to compare avg place / points like for like.
Under ~40 matches the numbers are noise.

## 6. Real examples

Point `--agents` at your own files (first one = hero, analysed) and `--arena` at a file, a glob, or a
folder. Built-ins (`starter idle rusher turtle`) can sit in the same list.

```sh
K=/home/hackersage/anywherefindme/agent/kakak
A=/home/hackersage/anywherefindme/agent/as/arena

python3 lab.py run --mode hero --engine inprocess --matches 240 --arena $A \
  --out ../results/v5tac-$(date +%m%d-%H%M) \
  --agents $K/agentV5_tactical.py $K/agentV2.py $K/agentV3.py $K/agentV4.py $K/agentV5.py $K/agentV9.py
```

```sh
# hero vs the 3 reference bots only
python3 lab.py run --agents $K/agentV5_tactical.py starter rusher turtle

# 2 agents given -> empty seats filled with a bot (--fill, default starter)
python3 lab.py run --agents $K/agentV5_tactical.py $K/agentV9.py --fill turtle

# analyse a different entry than the first (index into --agents)
python3 lab.py run --agents $K/agentV9.py $K/agentV5_tactical.py starter rusher --hero 1

# every arena you have: pass several paths, they get cycled
python3 lab.py run --arena $A $A/arena arenas --agents my_agent.py starter rusher turtle --matches 88

# the full field, every combination
python3 lab.py run --mode exhaustive --arena arenas --agents a.py b.py c.py d.py e.py

# your own agent's file name shows in the report as its label (the stem, no .py)
```

Other commands:

```sh
python3 lab.py serve --port 8765                                  # dashboard (127.0.0.1 only)
python3 lab.py gen-arena --seed 12 --out arenas/mine.json         # random 4-fold-symmetric arena
python3 lab.py check-arena arenas/mine.json                       # validate + print the grid
python3 lab.py repro results/run-A/repro --agent my_agent.py --board
```

Useful flags on `run`: `--bad-place 2` (what counts as a loss), `--save-replays all|bad|none`,
`--timeout-ms`, `--seed`. `python3 lab.py run --help` lists them all.

## 7. Dashboard

```sh
python3 lab.py serve --port 8765
```

Upload agents from the browser, pick mode / hero / matches / fill bot, watch the animated board,
and download the finished run. The dashboard is also the only path with **checkpoint resume**: rerun
the same configuration and it continues where it stopped. A changed configuration cannot resume into
an old run's checkpoint (the fingerprint includes mode, matches, hero, fill, seed).

## 8. Troubleshooting

| symptom | cause |
|---|---|
| `command not found: --jobs` or `permission denied: /path/agentV6.py` | you wrapped the command across lines **without** a trailing `\`. Every continued line needs `\` at its end and nothing after it |
| `argument --arena: expected at least one argument` | `$A` / `$K` were empty in that shell — variables do not survive a new terminal. `echo $A` to check |
| `hero mode needs at least 2 agents` | only one agent in `--agents`; add a rival or use the default field |
| `in-process mode needs a distinct agent file per seat` | same file twice in one match. Drop a copy or use `--engine subprocess` |
| agent seems passive, no errors anywhere | some agents swallow their own exceptions and return an empty bundle. `agentV5_tactical` does this unless you set `ARENA_STRICT=1` — then it raises and the traceback goes to `logs/` |
| `TIMEOUT` / `PROCESS_EXITED` faults in the report | your agent is slower than `--timeout-ms` per tick, or crashes. `--timeout-ms 2000` is *not* how the real host behaves; fix the agent |
| run feels slow | check who is in the field: heavy heuristic agents cost 5–6× more per tick than light ones, and arenas with 120 walls cost more than 64-wall arenas. Time per match is printed in `summary.md` |

## 9. Making the zip again (only if you edit the code)

```sh
cd ..            # DEADLOCK_ARENA_LAB/  (the folder holding package.py)
python3 package.py
```

It rebuilds `../DEADLOCK_ARENA_LAB.zip` from `arena_lab/` + `colab/`, excludes `__pycache__`, run
output, generated notebooks, and any file over 256 KB (replay dumps are data, not code — it prints
each skipped name so nothing disappears silently). `SETUP.md` ships as the zip's top-level `README.md`.

## 10. Honest limits

This is a local approximation of the rules, not the official judge: relative weaknesses are the
value, exact placements are not a prediction. Matches are deterministic for a given seed, arena and
field, so `--seed` is how you compare two versions fairly. In-process mode enforces no timeout, so a
hung agent wedges its worker — that is the trade for the speed, and why subprocess mode stays the default.
