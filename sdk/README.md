# DEADLOCK ’26 — Participant Starter Kit

Build your team's C++20 or Python 3.12 agent for Hollow Manor. One program
controls your Scout and Fighter using public observations. Each match has four
teams, with two or three registered people per team.

## Start here

1. Read `RULEBOOK.pdf` and `RULES.md`.
2. Choose the matching starter and SDK in `sdk/cpp20/` or `sdk/python3.12/`.
3. Build or run your agent, then run the local checks below.
4. Review `EXECUTION_LIMITS.md` before submitting your source.

## Contents

| Path | Purpose |
| --- | --- |
| `RULEBOOK.pdf` | Participant rules, dates and tournament format |
| `RULES.md` | Quick reference to public gameplay rules |
| `EXECUTION_LIMITS.md` | Source, runtime and protocol limits |
| `sdk/cpp20/` | C++20 SDK, starter, compatibility headers and JSON library |
| `sdk/python3.12/` | Python SDK and starter |
| `tools/smoke-test.py` | READY handshake and response-format checks |
| `tools/practice-scenarios.py` | Protocol checks, action reports and optional starter regressions |
| `practice/scenarios.json` | Editable synthetic practice observations |
| `viewer/index.html` | Offline replay viewer |
| `MANIFEST.json`, `SHA256SUMS.txt` | File inventory and integrity checks |

## Verify your download

From the extracted kit directory on Linux:

```sh
sha256sum -c SHA256SUMS.txt
(cd sdk && sha256sum -c SHA256SUMS.txt)
(cd sdk/cpp20 && sha256sum -c PORTABILITY_SHA256SUMS.txt)
(cd sdk/cpp20/vendor && sha256sum -c SHA256SUMS.txt)
```

## C++20

Keep the starter, SDK and bundled headers in their supplied folders. On Linux:

```sh
g++ -std=c++20 -O2 -pipe -I sdk/cpp20/compat -I sdk/cpp20 -I sdk/cpp20/vendor sdk/cpp20/starter_agent.cpp -o agent
python3.12 tools/smoke-test.py ./agent
python3.12 tools/practice-scenarios.py ./agent
```

## Python 3.12

Keep `agent_sdk.py` beside your agent source. No third-party Python packages
are required.

```sh
python3.12 tools/smoke-test.py python3.12 sdk/python3.12/starter_agent.py
python3.12 tools/practice-scenarios.py python3.12 sdk/python3.12/starter_agent.py
```

## Agent interface

Implement `decide(state)` and return an `ActionBundle`. The SDK handles the
initial READY response and the subsequent line-delimited JSON messages. Your
program stays running between ticks. Submit at most one action per living
unit, with at most two actions in a team response. Both units share the same
Flux pool and the same 1,000 ms decision deadline. Missing or dead units may
leave you with fewer than two actions; an empty action list is legal.

The starter demonstrates public observation fields, movement, relay capture,
harvesting, combat, defence and warning responses. Adapt it for your agent.
It routes toward reachable safe tiles before objectives, accounts for
visible threats and defence cooldown, and avoids visible rival relay claims.
A neutral relay may report contention from your own adjacency; that flag alone
does not make capture illegal. The policy reserves shared Flux before harvest
and uses only public observations. It is a baseline, with no guarantee of
survival, unseen collision avoidance or a particular match result.

Use the SDK's `agent_rng()` when you need a reproducible random stream.

## Diagnostics and protocol

Use `std::cerr`, `std::cout`, `printf` or Python `print()` for bounded diagnostics
with the supplied SDK and launch tools. Ordinary stdout is directed to the
private diagnostic stream, separate from protected NDJSON replies. Diagnostics
are allowed: the first 64 KiB per agent process are retained; excess is drained
and discarded. The local tools display up to 4 KiB of that retained output.
Excessive printing still consumes the same decision time budget.

Return action bundles through the SDK. Arbitrary text, invalid UTF-8, malformed
JSON or invalid enum values on the protected protocol channel are protocol
failures. Redirecting ordinary prints does not make arbitrary protocol writes
valid. Do not replace the SDK's protocol writer with your own print statements.

## Local checks and replays

The smoke test sends six synthetic frames and checks READY, correlation,
response shape, size, process communication and deadlines. It does not judge
strategy or determine whether a particular action will succeed in the game.

By default, the practice runner checks protocol and reports opening-snapshot
checks on 59 public observation fixtures. Well-formed invalid or unaffordable
individual actions are reported as WAIT substitutions; they do not make the
reply malformed. Costs are reserved in unit-priority order, before harvesting.
SCAN costs 1 Flux. A second consecutive successful DEFEND becomes WAIT; no
visible threat is required for a legal DEFEND. Immunity prohibits ATTACK and
CAPTURE, not DEFEND.

A valid MOVE request does not promise movement: bounds, static terrain, active
SEALs, occupants and simultaneous arrivals affect its outcome. Entering an
opening-tick occupied tile may work when its occupant moves away. PULSE damages
after movement on its scheduled tick; HUNT announces deployment rather than a
damaging area. Future warnings are not automatically active blockers. Moving
into danger can be legal even when it is a poor strategy.

Use these explicit modes when you want stronger checks:

```sh
# Official starter strategy regressions, including the original 59 scenarios:
python3.12 tools/practice-scenarios.py --starter ./agent
python3.12 tools/practice-scenarios.py --starter python3.12 sdk/python3.12/starter_agent.py

# Fail on predicted in-game WAIT substitutions (not protocol errors):
python3.12 tools/practice-scenarios.py --strict-actions ./agent

```

Starter assertions cover safety, objectives, defence, shared Flux and conservative
movement coordination. They apply to the official starter; another legal
strategy can pass general mode and fail `--starter`. Each scenario sequence is
repeated: general mode reports decision variation; `--starter` requires
identical replies. READY fields follow the worker's defaults for omitted empty
action/priority arrays and tolerate ignored metadata. The 5,000 ms startup deadline and
**1,000 ms per agent per tick (both units combined)** are enforced.

These tools run programs as your local user, so run only programs you trust.
They are not a sandbox or a full game simulator, do not resolve simultaneous
movement/combat, and do not calculate official scores or guarantee survival.
Action reports are fixture-level checks, not independent authoritative results.

Open `viewer/index.html` in a browser and choose a local schema-8 JSON replay.
The viewer displays the arena, units and objectives, with frame navigation
and playback controls. It works offline and does not recalculate match results.

## Submission

Submit one UTF-8 `.cpp` or `.py` source file, at most 1 MiB. Keep the supplied
SDK import/include names in your source. Your captain submits for the team
using the access instructions announced by the organizers. Follow the
published deadline and save your receipt and source SHA-256. A later accepted
revision replaces the earlier candidate before the cutoff. The latest
complete upload is frozen; an invalid latest upload has no earlier fallback.
There is no manual steering or source replacement during a match.

The event platform publishes submission availability and authoritative times.
The participant rulebook lists the event contacts and published links.

## Troubleshooting

- **Missing JSON header:** build from the kit directory using every `-I` path
  shown above; keep the bundled `vendor/` directory.
- **Python import error:** keep `agent_sdk.py` beside your source and use Python 3.12.
- **Protocol error:** return SDK action objects, preserve match/tick correlation,
  and keep each response within the published size limit.
- **Scenario failure:** check the reported layer. A protocol/process failure
  differs from an in-game WAIT substitution or an optional starter expectation.
  A protocol pass alone does not guarantee legal actions or successful movement.
- **Upload rejection:** check the language, extension, UTF-8 encoding, source
  size, captain access and announced cutoff.

The commands above were checked on Linux with GCC 16.2.1 and CPython 3.12.14.
macOS and Windows runtime compatibility has not been verified. Official match
execution uses Linux; C++20 and Python 3.12 are the supported languages.
