# Hollow Manor — Battlecode Memento Arena

A single-page simulator for our Battlecode entry. Pick four agents (or the same one four times), pick an arena, roll a seed, and watch the deterministic replay play out in a dungeon-styled canvas.

The simulation is the real harness: `engine.py` plus the original agents and arenas, executed in a Vercel Python function. Nothing about the match logic is reimplemented in TypeScript — the browser only renders schema-8 replays.

```
Browser (Vite + React + TS + Tailwind)
  │ POST /api/simulate {seed, arenaId, seats[4]}
  ▼
api/simulate.py → api/_lib/sim.py → engine.Match
  ├─ engine.py, runner.py, sdk/agent_sdk.py   (copied from the original arena lab)
  ├─ agents/*.py (15), bots/*.py (4), arenas/*.json (26)
  └─ {replay, meta, eventsByTick} (~300 KB)
  ▼
Canvas playback: interpolated frames, event effects, HUD, timeline, results
```

## Local development

Requirements: Node 20+, Python 3.14 (the harness was developed on 3.14; the deployed runtime is pinned by `.python-version`).

```bash
cd webapp
npm install
npm run dev            # Vite + stdlib dev API
```

Keep that terminal running while you use the app; press `Ctrl+C` to stop both services. If you only start the web page with `npm run dev:web`, start the API separately in another terminal with `npm run dev:api`. Vite proxies `/api` to `127.0.0.1:8000`.

| Script | Purpose |
|---|---|
| `npm run dev` | Start both local services (recommended) |
| `npm run dev:web` | Vite dev server only |
| `npm run dev:api` | Local HTTP wrapper around the Python function (`scripts/dev_api.py`) |
| `npm run dev:all` | Alias for `npm run dev` |
| `npm run build` | `tsc --noEmit` + production build to `dist/` |
| `npm test` | Vitest (arena parsing, playback math) |

## Tests and data sync

```bash
python3 tests/test_api_local.py   # validation, determinism, duplicates, timeout, HTTP contract
python3 tests/sim_parity.py       # byte parity: sim.py vs arena_lab/inprocess.play_match
npm test                          # frontend unit tests
npm run build                     # type-check + bundle
```

The Python sources under `api/_lib/` are committed copies of the harness so the Vercel root directory is self-contained. After changing the harness, agents, bots, or arenas upstream:

```bash
python3 scripts/sync_sim.py       # re-copy sources + arenas, refresh api/_lib/SOURCES.sha256
python3 scripts/gen_manifests.py  # regenerate src/data/fighters.ts and src/data/arenas.ts
```

`tests/sim_parity.py` is the guard against copy drift: it runs the same seed, arena, and field through the upstream in-process runner and through `sim.run_match`, then compares every frame and `final_state_hash`.

## Deploying to Vercel

1. Push the repository to GitHub.
2. Import it in Vercel and set **Root Directory** to `webapp/`. The Vite preset builds `dist/`; `api/simulate.py` and `api/health.py` are picked up as file-based Python functions.
3. Keep the project free of `requirements.txt` / `pyproject.toml` (there are none) so Vercel does not switch to a Python framework preset.
4. Check `GET /api/health` → `{"ok":true,"service":"hollow-manor-arena","engineSchema":8}`.

`vercel.json` pins `maxDuration: 60` for the simulation function and includes `api/_lib/**` in its bundle. A heavy 160-tick match measured ~15 s locally and ~300 KB of JSON, well inside the Hobby limits.

If function detection ever fails, deploy `webapp/api/` as a second Vercel project (Python preset) and set `VITE_SIM_API_BASE` for the frontend build. CORS is already enabled on the endpoint.

## API contract

```http
POST /api/simulate
{ "seed": 123456, "arenaId": "hollow_manor_default",
  "seats": [{ "agentId": "v12_universal" }, { "agentId": "xv2" },
            { "agentId": "bot_rusher" }, { "agentId": "v12_universal" }] }
```

- Exactly four seats, ids from `api/_lib/registry.py`; duplicates are allowed.
- Arena ids are the file stems in `api/_lib/arenas/`.
- Seed is an integer `0..2**31-1`. Body ≤ 2 KB; extra keys are rejected.
- `400` validation error, `504` simulation timeout, `500` internal error — always `{error: {code, detail}}`.
- Success: `{ replay, meta, eventsByTick }`. The replay is schema 8 and includes `final_state_hash`.

`match_id = "bc-" + sha256(f"{seed}|{arenaId}|{agent_ids}")[:16]`, so the same inputs reproduce the same match and the same agent RNG stream.

## Notes and limits

- **Agents are trusted Python here.** Each seat gets a fresh module instance per request, and the loop has a wall-clock guard (~55 s). There is no process isolation; this is for the team's own agents.
- **v1 is simulator-only**: no roster, history, or tournament pages.
- **Arbitrary languages** need the competition-style subprocess runner on a container backend. The wire contract (`agentId` only) and `VITE_SIM_API_BASE` were kept deliberately so that backend can be dropped in later, with per-tick timeouts and isolation for untrusted agents.
- Reference screenshots of the original arena belong in `reference/` at the repo root for a future art pass; v1 renders everything procedurally.
