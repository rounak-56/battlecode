# DEADLOCK ’26 — Participant Rules Reference

Read `RULEBOOK.pdf` for the complete participant rules, dates and tournament
format. This reference covers the public rules used by your agent.

## Teams, board and units

Each match has four teams. Each team has two or three registered people and
submits one C++20 or Python 3.12 program controlling two units on a 20×20 board.
A person may belong to only one team. Matches last at most 160 scored ticks.

| Unit | HP | Movement | Attack |
| --- | --- | --- | --- |
| Scout / Strider | 6 | Up to two consecutive tiles in one direction | 1 damage |
| Fighter / Bulwark | 10 | One tile | 2 damage |
| Warden Hunter | 4 | One tile | 1 damage |

Movement is north, east, south or west. Walls, relays and active SEAL cells are
impassable; wells are walkable. Units cannot turn during a two-step MOVE.
A stationary occupant or competing arrivals block a destination. Following a
unit that moves away can succeed; opposing two-unit swaps fail.

## Actions and Flux

| Action | Flux | Effect |
| --- | --- | --- |
| MOVE | 0 | Move within your unit's limit |
| ATTACK | 2 | Strike a visible adjacent nonimmune hostile unit |
| DEFEND | 1 | Reduce up to 2 total damage that tick; no consecutive use |
| HARVEST | 0 | Collect 3 Flux while standing on a charged well |
| CAPTURE | 1 | Claim a relay from an adjacent tile |
| SCAN | 1 | Expand team sight for the next tick |
| WAIT | 0 | Take no active action |

Each living unit takes at most one action per tick. Both units share Flux:
start at 6, cap at 14, regenerate 1 every three completed ticks with a living
unit. Costs are reserved before actions resolve. Same-tick harvesting cannot
fund those earlier reservations. Scout has default action priority; the agent
may supply a priority order. Invalid or unaffordable actions become WAIT.

A legal DEFEND does not require a visible threat; immunity does not prohibit
DEFEND. The no-consecutive-success rule still applies. Well-formed invalid or
unaffordable individual actions become WAIT; malformed protocol, crashes and
timeouts are whole-attempt failures.

Combat resolves before movement, so moving cannot evade an attack already
legal at tick start. Attacks are simultaneous. Two allied units attacking the
same target gain 1 combined bonus damage. Defence also applies to hazards.

Enemy units are visible within Manhattan distance 5 of an allied unit; walls
do not obstruct sight. SCAN expands range to 10 for the next tick. Terrain,
objectives and Warden warnings are public. Hidden enemy positions are not.

## Objectives and revival

There are four relays and eight Flux wells. A relay earns one point for every
two uncontested, uncorrupted owner-ticks. Enemy adjacency or CORRUPT pauses
scoring; ownership changes reset the counter. Ownership persists after leaving.
A fully eliminated team's relays become neutral; prior points are retained.
A charged well refills at the harvest tick plus six. Entering a well does not
harvest automatically. Player-involved combat deaths can leave 2 Flux drops.

Each team has one shared revival charge. Scout takes priority if both units
die together. Revival is due at death tick plus four; a blocked due spawn
receives up to three retries. A revived unit is immune on arrival and the next
tick, and cannot ATTACK or CAPTURE while immune. Full elimination requires
no living unit, no queued revival and no remaining revival charge.

## Warden warnings and safe zone

Respond to the public warnings in your observation:

| Warning | Timing | Public effect |
| --- | --- | --- |
| PULSE | Next tick | Marked 3×3 area deals 2 damage after movement |
| SEAL | Next two ticks | Marked cells block movement |
| CORRUPT | Next two ticks | Marked relay cannot accrue scoring ticks |
| HUNT | Three ticks before arrival | Announces a Hunter deployment |

Hunters can attack players but cannot capture or contest relays. A new Hunter
cannot move or attack on its arrival tick. Warden target-selection strategy
is not supplied to participants.

The late-game safe zone is a Manhattan diamond around the four centre tiles
(9,9), (10,9), (9,10), (10,10). Each contraction is announced five ticks early.
After movement, exposed units take 2 damage per tick before PULSE damage;
immunity and DEFEND apply.

| Warning tick | Start tick | Safe radius |
| --- | --- | --- |
| 111 | 116 | 14 |
| 121 | 126 | 10 |
| 131 | 136 | 7 |
| 141 | 146 | 4 |
| 151 | 156 | 2 |

## Ranking and tournament

Teams not fully eliminated rank above eliminated teams. Among surviving teams,
compare relay points, surviving HP, then fewer player-unit deaths. Among
eliminated teams, compare later elimination tick, then relay points. Exact
equality is a match tie. Placements award 4 / 3 / 2 / 1 tournament points;
tied teams split the points for their occupied positions.

Round 1 consists of 16 reference matches and 16 pool matches per team, weighted
equally. The top 32 qualify and four alternates are identified. Onsite stages
advance 32→16→8→4→1, with four matches per team in each cut and eight in the final.

Boundary ties use applicable comparable head-to-head results, average relay
points, average survival tick and, when required, a common 16-match reference
series. A remaining exact boundary tie stops advancement until resolved under
the published rules. See the participant rulebook for the complete procedure.
