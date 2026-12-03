# DEADLOCK arena-lab report: `agentXv2`

48 matches. Hero placed: 1st: 9, 2nd: 16, 3rd: 9, 4th: 14. Bad matches (placed 3+ or critical fault): **23**.

> Local approximation of the rules, not the official judge. Use it to find relative weaknesses, not to predict exact scores.

## Leaderboard

| agent | matches | avg place | avg pts | win % | relay pts | HP left | deaths | survive % | avg ms | max ms | faults |
|---|---|---|---|---|---|---|---|---|---|---|---|
| agentX | 48 | 1.77 | 3.23 | 54 | 63.92 | 9.0 | 0.75 | 96 | 118.5 | 451 | 0 |
| agentV5 | 48 | 2.56 | 2.44 | 12 | 46.94 | 7.7 | 1.12 | 94 | 130.0 | 481 | 0 |
| agentXv2 **(hero)** | 48 | 2.58 | 2.42 | 19 | 48.29 | 8.9 | 0.62 | 96 | 126.1 | 611 | 0 |
| starter | 48 | 3.08 | 1.92 | 15 | 45.15 | 3.9 | 2.12 | 62 | 13.7 | 130 | 0 |

## Where is the hero weak? (ranked by impact)

`impact` = matches with the tag x (avg place with tag - avg place without). Higher = fix this first. Critical faults are always on top.

| problem | matches | share | avg place with | avg place without | impact | meaning |
|---|---|---|---|---|---|---|
| **ZONE_DAMAGE** | 9 | 19% | 3.22 | 2.44 | +7.1 | took safe-zone damage 2+ times |
| **DIED_OUTSIDE_ZONE** | 7 | 15% | 3.43 | 2.44 | +6.9 | unit died outside the shrinking safe zone |
| **LOST_DUEL** | 16 | 33% | 2.81 | 2.47 | +5.5 | killed in a 1-on-1 melee |
| **HERO_ELIMINATED** | 2 | 4% | 4.00 | 2.52 | +3.0 | whole team died (no revival left) |
| **DIED_TO_PULSE** | 2 | 4% | 4.00 | 2.52 | +3.0 | unit died while standing in an announced PULSE area |
| **DIED_SPLIT** | 2 | 4% | 4.00 | 2.52 | +3.0 | unit died > 8 tiles away from its ally |
| **FLUX_WASTED** | 47 | 98% | 2.62 | 1.00 | +1.6 | 12+ Flux lost to the cap (hoarding at 14) |
| **BLOCKED_MOVES** | 1 | 2% | 3.00 | 2.57 | +0.4 | 15+ legal MOVEs failed in resolution |
| **PULSE_DAMAGE** | 8 | 17% | 2.62 | 2.58 | +0.4 | took PULSE damage 2+ times (avoidable: always announced) |
| **RELAYS_LOST** | 48 | 100% | 2.58 | - | +0.0 | enemies flipped 3+ of your relays |
| **OSCILLATING** | 9 | 19% | 2.56 | 2.59 | -0.3 | a unit bounced between two tiles 8+ times |
| **OUTNUMBERED** | 2 | 4% | 2.00 | 2.61 | -1.2 | killed with 2+ enemies adjacent / 2+ attackers |
| **KILLED_BY_HUNTER** | 3 | 6% | 2.00 | 2.62 | -1.9 | Warden Hunter took part in a kill |

## Hero vs the rest of the field (per-match averages)

| metric | hero | field avg |
|---|---|---|
| relay_points | 48.29 | 52.00 |
| captures | 15.10 | 16.96 |
| harvests | 1.06 | 3.15 |
| dmg_dealt | 6.31 | 9.17 |
| dmg_taken_ATTACK | 4.98 | 9.17 |
| dmg_taken_HUNTER | 1.69 | 3.11 |
| dmg_taken_PULSE | 1.21 | 0.74 |
| dmg_taken_ZONE | 1.71 | 1.75 |
| player_deaths | 0.62 | 1.33 |
| flux_wasted | 23.12 | 19.58 |
| invalid_total | 0.00 | 0.00 |
| moves_blocked | 2.42 | 5.81 |
| wait_both | 0.46 | 0.16 |
| low_flux_ticks | 0.46 | 1.65 |
| relays_lost | 13.90 | 16.03 |

## Hero average place by situation

**seat (spawn corner)**

| value | matches | avg place |
|---|---|---|
| team 0 | 12 | 3.17 |
| team 2 | 12 | 2.50 |
| team 1 | 12 | 2.33 |
| team 3 | 12 | 2.33 |

**arena**

| value | matches | avg place |
|---|---|---|
| EXTREME_MANOR_03 | 12 | 2.83 |
| EXTREME_MANOR_01 | 12 | 2.83 |
| EXTREME_MANOR_02 | 12 | 2.33 |
| Hollow Manor - Basic | 12 | 2.33 |

**opponent present**

| value | matches | avg place |
|---|---|---|
| starter | 48 | 2.58 |
| agentX | 48 | 2.58 |
| agentV5 | 48 | 2.58 |

## Bad matches (worst first)

### a00_h2_m0008: placed 4  |  arena `EXTREME_MANOR_01`  |  team seat 2  |  vs starter, agentX, agentV5
- **LOST_DUEL** @t138: STRIDER 31 at (14, 6) vs team ['0']
- **DIED_OUTSIDE_ZONE** @t147: STRIDER 31 at (10, 3) outside safe zone {'ZONE': 2}
- **RELAYS_LOST** @t15: 11 flipped at ticks [15, 33, 35, 42, 59, 67]
- **FLUX_WASTED**: 25 Flux lost at cap
- **ZONE_DAMAGE**: 3 hits, 6 dmg
- files: [trace](traces/a00_h2_m0008.txt), repro: `repro/a00_h2_m0008_t015.json`, `repro/a00_h2_m0008_t138.json`, `repro/a00_h2_m0008_t147.json`

### a03_h0_m0003: placed 4  |  arena `EXTREME_MANOR_03`  |  team seat 0  |  vs agentX, agentV5, starter
- **RELAYS_LOST** @t15: 12 flipped at ticks [15, 21, 28, 42, 51, 56]
- **FLUX_WASTED**: 30 Flux lost at cap
- files: [trace](traces/a03_h0_m0003.txt), repro: `repro/a03_h0_m0003_t015.json`

### a01_h0_m0009: placed 4  |  arena `Hollow Manor - Basic`  |  team seat 0  |  vs agentX, agentV5, starter
- **RELAYS_LOST** @t20: 7 flipped at ticks [20, 27, 35, 45, 72, 104]
- **FLUX_WASTED**: 30 Flux lost at cap
- **OSCILLATING** @t40: 9 bounces starting tick 40
- files: [trace](traces/a01_h0_m0009.txt), repro: `repro/a01_h0_m0009_t020.json`, `repro/a01_h0_m0009_t040.json`

### a00_h0_m0004: placed 4  |  arena `EXTREME_MANOR_01`  |  team seat 0  |  vs agentV5, starter, agentX
- **LOST_DUEL** @t160: BULWARK 12 at (12, 9) vs team ['3']
- **RELAYS_LOST** @t30: 10 flipped at ticks [30, 32, 39, 47, 63, 89]
- **FLUX_WASTED**: 31 Flux lost at cap
- files: [trace](traces/a00_h0_m0004.txt), repro: `repro/a00_h0_m0004_t030.json`, `repro/a00_h0_m0004_t160.json`

### a00_h1_m0000: placed 4  |  arena `EXTREME_MANOR_01`  |  team seat 1  |  vs agentX, agentV5, starter
- **RELAYS_LOST** @t19: 14 flipped at ticks [19, 38, 51, 61, 61, 73]
- **FLUX_WASTED**: 22 Flux lost at cap
- files: [trace](traces/a00_h1_m0000.txt), repro: `repro/a00_h1_m0000_t019.json`

### a02_h0_m0010: placed 4  |  arena `EXTREME_MANOR_02`  |  team seat 0  |  vs agentV5, starter, agentX
- **DIED_TO_PULSE** @t160: STRIDER 11 at (8, 11) stood in announced PULSE area {'PULSE': 2}
- **RELAYS_LOST** @t14: 20 flipped at ticks [14, 19, 21, 26, 38, 46]
- **FLUX_WASTED**: 15 Flux lost at cap
- **PULSE_DAMAGE**: 2 hits, 4 dmg
- files: [trace](traces/a02_h0_m0010.txt), repro: `repro/a02_h0_m0010_t014.json`, `repro/a02_h0_m0010_t160.json`

### a02_h1_m0006: placed 4  |  arena `EXTREME_MANOR_02`  |  team seat 1  |  vs agentX, agentV5, starter
- **LOST_DUEL** @t84: STRIDER 21 at (5, 13) vs team ['2']
- **RELAYS_LOST** @t11: 12 flipped at ticks [11, 20, 49, 64, 77, 86]
- **FLUX_WASTED**: 30 Flux lost at cap
- files: [trace](traces/a02_h1_m0006.txt), repro: `repro/a02_h1_m0006_t011.json`, `repro/a02_h1_m0006_t084.json`

### a02_h2_m0006: placed 4  |  arena `EXTREME_MANOR_02`  |  team seat 2  |  vs agentX, agentV5, starter
- **RELAYS_LOST** @t14: 12 flipped at ticks [14, 22, 30, 31, 37, 44]
- **FLUX_WASTED**: 22 Flux lost at cap
- files: [trace](traces/a02_h2_m0006.txt), repro: `repro/a02_h2_m0006_t014.json`

### a03_h2_m0007: placed 4  |  arena `EXTREME_MANOR_03`  |  team seat 2  |  vs agentV5, starter, agentX
- **RELAYS_LOST** @t13: 16 flipped at ticks [13, 31, 35, 43, 48, 55]
- **FLUX_WASTED**: 28 Flux lost at cap
- files: [trace](traces/a03_h2_m0007.txt), repro: `repro/a03_h2_m0007_t013.json`

### a01_h2_m0001: placed 4  |  arena `Hollow Manor - Basic`  |  team seat 2  |  vs agentV5, starter, agentX
- **DIED_OUTSIDE_ZONE** @t150: BULWARK 32 at (11, 5) outside safe zone {'ZONE': 2}
- **RELAYS_LOST** @t15: 17 flipped at ticks [15, 22, 29, 40, 48, 59]
- **FLUX_WASTED**: 25 Flux lost at cap
- **OSCILLATING** @t15: 17 bounces starting tick 15
- **ZONE_DAMAGE**: 7 hits, 14 dmg
- files: [trace](traces/a01_h2_m0001.txt), repro: `repro/a01_h2_m0001_t015.json`, `repro/a01_h2_m0001_t150.json`

### a03_h0_m0007: placed 4  |  arena `EXTREME_MANOR_03`  |  team seat 0  |  vs agentV5, starter, agentX
- **DIED_OUTSIDE_ZONE** @t160: BULWARK 12 at (12, 11) outside safe zone {'ZONE': 2}
- **RELAYS_LOST** @t15: 12 flipped at ticks [15, 19, 33, 49, 52, 66]
- **FLUX_WASTED**: 30 Flux lost at cap
- **ZONE_DAMAGE**: 5 hits, 10 dmg
- files: [trace](traces/a03_h0_m0007.txt), repro: `repro/a03_h0_m0007_t015.json`, `repro/a03_h0_m0007_t160.json`

### a01_h0_m0001: placed 4  |  arena `Hollow Manor - Basic`  |  team seat 0  |  vs agentV5, starter, agentX
- **LOST_DUEL** @t154: STRIDER 11 at (10, 8) vs team ['3']
- **RELAYS_LOST** @t44: 13 flipped at ticks [44, 64, 72, 83, 84, 99]
- **FLUX_WASTED**: 18 Flux lost at cap
- files: [trace](traces/a01_h0_m0001.txt), repro: `repro/a01_h0_m0001_t044.json`, `repro/a01_h0_m0001_t154.json`

### a00_h1_m0008: placed 4  |  arena `EXTREME_MANOR_01`  |  team seat 1  |  vs starter, agentX, agentV5
- **HERO_ELIMINATED** @t148: eliminated at tick 148
- **LOST_DUEL** @t136: STRIDER 21 at (14, 6) vs team ['3']
- **DIED_OUTSIDE_ZONE** @t147: STRIDER 21 at (5, 12) outside safe zone {'ZONE': 2}
- **DIED_SPLIT** @t147: STRIDER 21 at (5, 12), ally 15 tiles away
- **DIED_OUTSIDE_ZONE** @t148: BULWARK 22 at (16, 7) outside safe zone {'HUNTER': 1, 'ZONE': 2}
- **KILLED_BY_HUNTER** @t148: BULWARK 22 at (16, 7) {'HUNTER': 1, 'ZONE': 2}
- **RELAYS_LOST** @t22: 17 flipped at ticks [22, 23, 25, 33, 36, 42]
- **FLUX_WASTED**: 16 Flux lost at cap
- **PULSE_DAMAGE**: 2 hits, 4 dmg
- **ZONE_DAMAGE**: 5 hits, 10 dmg
- files: [trace](traces/a00_h1_m0008.txt), repro: `repro/a00_h1_m0008_t022.json`, `repro/a00_h1_m0008_t136.json`, `repro/a00_h1_m0008_t147.json`, `repro/a00_h1_m0008_t148.json`

### a00_h3_m0008: placed 4  |  arena `EXTREME_MANOR_01`  |  team seat 3  |  vs starter, agentX, agentV5
- **HERO_ELIMINATED** @t156: eliminated at tick 156
- **DIED_TO_PULSE** @t141: BULWARK 42 at (5, 9) stood in announced PULSE area {'PULSE': 2}
- **LOST_DUEL** @t155: STRIDER 41 at (9, 7) vs team ['0']
- **DIED_SPLIT** @t155: STRIDER 41 at (9, 7), ally 13 tiles away
- **DIED_OUTSIDE_ZONE** @t156: BULWARK 42 at (15, 13) outside safe zone {'ZONE': 2}
- **RELAYS_LOST** @t18: 14 flipped at ticks [18, 19, 26, 28, 35, 45]
- **FLUX_WASTED**: 15 Flux lost at cap
- **PULSE_DAMAGE**: 3 hits, 6 dmg
- **ZONE_DAMAGE**: 5 hits, 10 dmg
- files: [trace](traces/a00_h3_m0008.txt), repro: `repro/a00_h3_m0008_t018.json`, `repro/a00_h3_m0008_t141.json`, `repro/a00_h3_m0008_t155.json`, `repro/a00_h3_m0008_t156.json`

### a03_h3_m0007: placed 3  |  arena `EXTREME_MANOR_03`  |  team seat 3  |  vs agentV5, starter, agentX
- **LOST_DUEL** @t57: BULWARK 42 at (12, 8) vs team ['1']
- **RELAYS_LOST** @t18: 7 flipped at ticks [18, 29, 45, 68, 72, 73]
- **FLUX_WASTED**: 22 Flux lost at cap
- **OSCILLATING** @t107: 24 bounces starting tick 107
- files: [trace](traces/a03_h3_m0007.txt), repro: `repro/a03_h3_m0007_t018.json`, `repro/a03_h3_m0007_t057.json`, `repro/a03_h3_m0007_t107.json`

### a02_h0_m0006: placed 3  |  arena `EXTREME_MANOR_02`  |  team seat 0  |  vs agentX, agentV5, starter
- **RELAYS_LOST** @t14: 13 flipped at ticks [14, 22, 25, 33, 55, 66]
- **FLUX_WASTED**: 28 Flux lost at cap
- files: [trace](traces/a02_h0_m0006.txt), repro: `repro/a02_h0_m0006_t014.json`

### a03_h3_m0011: placed 3  |  arena `EXTREME_MANOR_03`  |  team seat 3  |  vs starter, agentX, agentV5
- **RELAYS_LOST** @t13: 12 flipped at ticks [13, 22, 28, 36, 61, 77]
- **FLUX_WASTED**: 32 Flux lost at cap
- **PULSE_DAMAGE**: 2 hits, 4 dmg
- files: [trace](traces/a03_h3_m0011.txt), repro: `repro/a03_h3_m0011_t013.json`

### a01_h3_m0001: placed 3  |  arena `Hollow Manor - Basic`  |  team seat 3  |  vs agentV5, starter, agentX
- **LOST_DUEL** @t148: BULWARK 42 at (13, 10) vs team ['2']
- **RELAYS_LOST** @t14: 25 flipped at ticks [14, 17, 23, 28, 31, 35]
- **FLUX_WASTED**: 12 Flux lost at cap
- **ZONE_DAMAGE**: 3 hits, 6 dmg
- files: [trace](traces/a01_h3_m0001.txt), repro: `repro/a01_h3_m0001_t014.json`, `repro/a01_h3_m0001_t148.json`

### a03_h0_m0011: placed 3  |  arena `EXTREME_MANOR_03`  |  team seat 0  |  vs starter, agentX, agentV5
- **RELAYS_LOST** @t15: 12 flipped at ticks [15, 16, 23, 24, 35, 47]
- **FLUX_WASTED**: 25 Flux lost at cap
- files: [trace](traces/a03_h0_m0011.txt), repro: `repro/a03_h0_m0011_t015.json`

### a03_h2_m0011: placed 3  |  arena `EXTREME_MANOR_03`  |  team seat 2  |  vs starter, agentX, agentV5
- **RELAYS_LOST** @t24: 10 flipped at ticks [24, 29, 51, 62, 70, 97]
- **FLUX_WASTED**: 25 Flux lost at cap
- **OSCILLATING** @t68: 14 bounces starting tick 68
- files: [trace](traces/a03_h2_m0011.txt), repro: `repro/a03_h2_m0011_t024.json`, `repro/a03_h2_m0011_t068.json`

### a00_h2_m0000: placed 3  |  arena `EXTREME_MANOR_01`  |  team seat 2  |  vs agentX, agentV5, starter
- **LOST_DUEL** @t157: STRIDER 31 at (12, 10) vs team ['0']
- **RELAYS_LOST** @t18: 12 flipped at ticks [18, 21, 30, 38, 56, 56]
- **FLUX_WASTED**: 25 Flux lost at cap
- **BLOCKED_MOVES**: 30 failed MOVEs
- files: [trace](traces/a00_h2_m0000.txt), repro: `repro/a00_h2_m0000_t018.json`, `repro/a00_h2_m0000_t157.json`

### a03_h1_m0011: placed 3  |  arena `EXTREME_MANOR_03`  |  team seat 1  |  vs starter, agentX, agentV5
- **LOST_DUEL** @t144: STRIDER 21 at (13, 11) vs team ['0']
- **DIED_OUTSIDE_ZONE** @t153: STRIDER 21 at (5, 12) outside safe zone {'ZONE': 2}
- **RELAYS_LOST** @t19: 15 flipped at ticks [19, 23, 28, 32, 40, 54]
- **FLUX_WASTED**: 14 Flux lost at cap
- **ZONE_DAMAGE**: 3 hits, 6 dmg
- files: [trace](traces/a03_h1_m0011.txt), repro: `repro/a03_h1_m0011_t019.json`, `repro/a03_h1_m0011_t144.json`, `repro/a03_h1_m0011_t153.json`

### a00_h0_m0000: placed 3  |  arena `EXTREME_MANOR_01`  |  team seat 0  |  vs agentX, agentV5, starter
- **RELAYS_LOST** @t14: 6 flipped at ticks [14, 23, 26, 87, 88, 115]
- **FLUX_WASTED**: 19 Flux lost at cap
- **OSCILLATING** @t45: 15 bounces starting tick 45
- files: [trace](traces/a00_h0_m0000.txt), repro: `repro/a00_h0_m0000_t014.json`, `repro/a00_h0_m0000_t045.json`
