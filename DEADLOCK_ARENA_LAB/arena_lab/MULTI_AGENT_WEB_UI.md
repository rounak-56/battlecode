# Live exhaustive multi-agent tournament

Both browser labs now support exhaustive four-agent combination tournaments.

## Rules and match counts

- Select at least four Python agent entrypoints. Leave shared helper modules unchecked.
- Every match contains exactly four distinct selected agents.
- Every unique four-agent combination runs exactly once on each selected arena.
- Matches are grouped by arena and arenas execute sequentially in the order selected from the uploaded folder.
- Formula: `total matches = C(selected agents, 4) × selected arenas`.

Examples:

| Agents | Arenas | Matches per arena | Total matches |
|---:|---:|---:|---:|
| 4 | 1 | 1 | 1 |
| 5 | 1 | 5 | 5 |
| 10 | 2 | 210 | 420 |
| 10 | 15 | 210 | 3,150 |
| 12 | 2 | 495 | 990 |

For 10 agents and 2 arenas, the exhaustive total is 420, not 3,150. A total of 3,150 corresponds to 10 agents across 15 arenas.

## Live experience

- Arena 1 starts first; later arenas remain in WAITING until their turn.
- The active match streams actual engine snapshots into the existing canvas replay viewer.
- Pause, resume, and stop controls are available; stopping preserves completed matches and writes a partial report.
- Completed match rows are sent incrementally to the browser.
- Leaderboards refresh as matches finish; arena-specific standings appear when each arena completes.
- The overall podium appears when the entire tournament finishes.
- Replay, trace, event, and repro artifacts are persisted to disk after each match so the server does not need to retain all replay frames in memory.

## Run

Start the lab with `./start_both.sh` and open Engine A at `http://127.0.0.1:8765` or Engine B at `http://127.0.0.1:8766`.

Select agent and arena folders, check the actual standalone agent entrypoints, and click **Start exhaustive live tournament**. The browser displays the exact projected match count before execution.

The live animation intentionally runs one match at a time so the viewer can show the actual current match without mixing snapshots from concurrent matches. Each completed match is saved and available to replay immediately.

## Local limits and trust

The web service accepts up to 25,000 scheduled matches per run. Large tournaments can take substantial time and disk space because every replay and trace is saved. Uploaded agents execute locally with the permissions of the current user; only run code you trust and keep the service bound to localhost.


## Two schedules: pick the one that matches the question

| Mode | Match count | Use it when |
|---|---|---|
| **Hero only - fast** | the number you type (rounded up to whole 4-match rotations) | you want to know where *your* agent loses. The hero plays in every single match. |
| **Exhaustive - every 4-agent group** | C(agents, 4) x arenas x repetitions | you want a full head-to-head table across a field of agents. |

In hero-only mode the hero rotates through all four spawn seats (so seat advantage is averaged out)
and the three opposite seats are drawn from your other selected entrypoints. With fewer than three
rivals selected, the **Fill bot** you pick stands in for the missing seats. This needs only 2
selected entrypoints, not 4.

The dashboard shows the projected count and a live ETA measured from the run itself, not from a
table of constants. For scale on an 8-core machine at 3 workers across the 26 shipped arenas: 120
hero-mode matches took 80 s (~0.67 s/match), so 200 matches is about 2 minutes, while a 15,730-match
exhaustive run of the same field is ~2.9 h. The arena mix matters a lot - matches on the EXTREME_MANOR
maps run far longer than a quiet Hollow Manor - so treat the printed ETA as the real number.

The two schedules have different checkpoint identities: a hero-only run will not silently resume into
an exhaustive checkpoint of the same agents, arenas and seed.
