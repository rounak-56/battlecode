# DEADLOCK arena-lab report: `agentV5_tactical`

240 matches. Hero placed: 1st: 95, 2nd: 68, 3rd: 50, 4th: 27. Bad matches (placed 3+ or critical fault): **77**.

> Local approximation of the rules, not the official judge. Use it to find relative weaknesses, not to predict exact scores.

## Leaderboard

| agent | matches | avg place | avg pts | win % | relay pts | HP left | deaths | survive % | avg ms | max ms | faults |
|---|---|---|---|---|---|---|---|---|---|---|---|
| agentV5_tactical **(hero)** | 240 | 2.04 | 2.96 | 40 | 60.76 | 8.7 | 0.82 | 95 | 68.4 | 436 | 0 |
| agentV9 | 84 | 2.17 | 2.83 | 32 | 59.48 | 9.0 | 0.77 | 98 | 66.2 | 243 | 0 |
| agentV4 | 60 | 2.17 | 2.83 | 30 | 67.43 | 6.4 | 1.47 | 85 | 69.9 | 489 | 0 |
| agentV2 | 56 | 2.29 | 2.71 | 30 | 53.86 | 6.8 | 1.11 | 95 | 69.0 | 238 | 0 |
| starter | 36 | 2.39 | 2.61 | 39 | 45.94 | 5.1 | 1.83 | 78 | 6.9 | 38 | 0 |
| agentV10_hybrid_neural | 68 | 2.40 | 2.60 | 25 | 52.12 | 7.7 | 1.12 | 91 | 71.3 | 386 | 0 |
| agentV11_generalist | 84 | 2.42 | 2.58 | 25 | 50.50 | 7.5 | 1.12 | 89 | 68.1 | 378 | 0 |
| agentV12_universal | 48 | 2.50 | 2.50 | 15 | 55.02 | 7.5 | 1.17 | 92 | 66.6 | 482 | 0 |
| agentV3 | 84 | 2.52 | 2.48 | 15 | 50.98 | 7.6 | 0.93 | 94 | 66.5 | 351 | 0 |
| agentV5 | 60 | 2.58 | 2.42 | 17 | 48.60 | 7.2 | 1.08 | 97 | 76.6 | 294 | 0 |
| turtle | 80 | 3.69 | 1.31 | 1 | 85.65 | 0.0 | 2.99 | 1 | 1.1 | 28 | 0 |
| rusher | 60 | 3.95 | 1.05 | 0 | 0.00 | 0.3 | 2.95 | 5 | 1.3 | 26 | 0 |

## Where is the hero weak? (ranked by impact)

`impact` = matches with the tag x (avg place with tag - avg place without). Higher = fix this first. Critical faults are always on top.

| problem | matches | share | avg place with | avg place without | impact | meaning |
|---|---|---|---|---|---|---|
| **DIED_OUTSIDE_ZONE** | 76 | 32% | 2.37 | 1.88 | +36.8 | unit died outside the shrinking safe zone |
| **ZONE_DAMAGE** | 83 | 35% | 2.29 | 1.90 | +31.9 | took safe-zone damage 2+ times |
| **OSCILLATING** | 117 | 49% | 2.13 | 1.95 | +20.7 | a unit bounced between two tiles 8+ times |
| **HERO_ELIMINATED** | 13 | 5% | 3.23 | 1.97 | +16.4 | whole team died (no revival left) |
| **DIED_SPLIT** | 73 | 30% | 2.15 | 1.99 | +11.9 | unit died > 8 tiles away from its ally |
| **KILLED_BY_HUNTER** | 52 | 22% | 2.21 | 1.99 | +11.6 | Warden Hunter took part in a kill |
| **FLUX_WASTED** | 234 | 98% | 2.04 | 2.00 | +9.0 | 12+ Flux lost to the cap (hoarding at 14) |
| **LOST_DUEL** | 27 | 11% | 2.30 | 2.00 | +7.9 | killed in a 1-on-1 melee |
| **RELAY_CONTESTED** | 2 | 1% | 4.00 | 2.02 | +4.0 | your relays were contested > 40% of owned ticks |
| **DIED_TO_PULSE** | 18 | 8% | 2.22 | 2.02 | +3.6 | unit died while standing in an announced PULSE area |
| **BLOCKED_MOVES** | 25 | 10% | 2.16 | 2.02 | +3.4 | 15+ legal MOVEs failed in resolution |
| **OUTNUMBERED** | 23 | 10% | 2.09 | 2.03 | +1.3 | killed with 2+ enemies adjacent / 2+ attackers |
| **DIED_LOW_FLUX** | 6 | 2% | 2.17 | 2.03 | +0.8 | died with < 2 Flux (could not attack or defend) |
| **PULSE_DAMAGE** | 40 | 17% | 2.05 | 2.04 | +0.6 | took PULSE damage 2+ times (avoidable: always announced) |
| **RELAYS_LOST** | 240 | 100% | 2.04 | - | +0.0 | enemies flipped 3+ of your relays |
| **FLUX_STARVED** | 1 | 0% | 2.00 | 2.04 | -0.0 | Flux < 2 on > 40% of ticks |

## Hero vs the rest of the field (per-match averages)

| metric | hero | field avg |
|---|---|---|
| relay_points | 60.76 | 53.04 |
| captures | 14.64 | 12.52 |
| harvests | 1.72 | 1.81 |
| dmg_dealt | 3.65 | 7.72 |
| dmg_taken_ATTACK | 3.21 | 7.67 |
| dmg_taken_HUNTER | 2.86 | 3.05 |
| dmg_taken_PULSE | 1.54 | 1.96 |
| dmg_taken_ZONE | 3.63 | 3.10 |
| player_deaths | 0.82 | 1.48 |
| flux_wasted | 26.07 | 20.37 |
| invalid_total | 0.00 | 0.00 |
| moves_blocked | 6.22 | 8.09 |
| wait_both | 0.05 | 10.24 |
| low_flux_ticks | 1.18 | 3.21 |
| relays_lost | 13.48 | 11.56 |

## Hero average place by situation

**seat (spawn corner)**

| value | matches | avg place |
|---|---|---|
| team 1 | 60 | 2.28 |
| team 0 | 60 | 2.10 |
| team 2 | 60 | 1.93 |
| team 3 | 60 | 1.83 |

**arena**

| value | matches | avg place |
|---|---|---|
| generated_3 | 8 | 2.88 |
| EXTREME_MANOR_05 | 12 | 2.67 |
| EXTREME_MANOR_07 | 12 | 2.67 |
| Hollow Manor - Basic | 12 | 2.33 |
| EXTREME_MANOR_04 | 12 | 2.25 |
| EXTREME_MANOR_08 | 8 | 2.25 |
| EXTREME_MANOR_10 | 8 | 2.25 |
| Hollow Manor Extreme 04 | 8 | 2.25 |
| EXTREME_MANOR_09 | 8 | 2.12 |
| Hollow Manor Extreme 03 | 8 | 2.12 |
| generated_2 | 8 | 2.12 |
| EXTREME-01-CROSSFIRE | 8 | 2.00 |
| EXTREME-07-NIGHTMARE | 8 | 2.00 |
| Hollow Manor — Grand Foyer | 8 | 1.88 |
| EXTREME-04-SHATTERED | 8 | 1.88 |
| EXTREME-05-SPIRAL | 8 | 1.88 |
| EXTREME-06-GAUNTLET | 8 | 1.88 |
| EXTREME_MANOR_02 | 12 | 1.83 |
| EXTREME_MANOR_06 | 12 | 1.83 |
| EXTREME_MANOR_01 | 12 | 1.75 |
| hollow_manor_default | 8 | 1.75 |
| EXTREME_MANOR_03 | 12 | 1.67 |
| Hollow Manor Extreme 01 | 8 | 1.62 |
| EXTREME-03-FORTRESS | 8 | 1.62 |
| EXTREME-02-SWITCHBACK | 8 | 1.62 |
| Hollow Manor Extreme 02 | 8 | 1.50 |

**opponent present**

| value | matches | avg place |
|---|---|---|
| agentV10_hybrid_neural | 68 | 2.34 |
| agentV3 | 84 | 2.15 |
| agentV11_generalist | 84 | 2.15 |
| starter | 36 | 2.14 |
| agentV4 | 60 | 2.13 |
| agentV5 | 60 | 2.13 |
| agentV2 | 56 | 2.09 |
| agentV9 | 84 | 1.99 |
| agentV12_universal | 48 | 1.85 |
| turtle | 80 | 1.79 |
| rusher | 60 | 1.62 |

## Bad matches (worst first)

### a07_h0_m0007: placed 4  |  arena `EXTREME_MANOR_07`  |  team seat 0  |  vs agentV11_generalist, agentV10_hybrid_neural, agentV4
- **DIED_TO_PULSE** @t159: STRIDER 11 at (8, 10) stood in announced PULSE area {'PULSE': 2}
- **RELAYS_LOST** @t15: 23 flipped at ticks [15, 23, 27, 30, 32, 35]
- **FLUX_WASTED**: 22 Flux lost at cap
- **OSCILLATING** @t50: 8 bounces starting tick 50
- **PULSE_DAMAGE**: 2 hits, 4 dmg
- **ZONE_DAMAGE**: 2 hits, 4 dmg
- files: [replay](replays/a07_h0_m0007.json), [trace](traces/a07_h0_m0007.txt), repro: `repro\a07_h0_m0007_t015.json`, `repro\a07_h0_m0007_t050.json`, `repro\a07_h0_m0007_t159.json`

### a11_h1_m0037: placed 4  |  arena `EXTREME_MANOR_10`  |  team seat 1  |  vs agentV9, agentV3, agentV2
- **RELAYS_LOST** @t21: 12 flipped at ticks [21, 30, 39, 44, 49, 99]
- **FLUX_WASTED**: 35 Flux lost at cap
- **OSCILLATING** @t70: 14 bounces starting tick 70
- files: [replay](replays/a11_h1_m0037.json), [trace](traces/a11_h1_m0037.txt), repro: `repro\a11_h1_m0037_t021.json`, `repro\a11_h1_m0037_t070.json`

### a01_h1_m0053: placed 4  |  arena `Hollow Manor - Basic`  |  team seat 1  |  vs agentV12_universal, starter, agentV4
- **RELAYS_LOST** @t21: 17 flipped at ticks [21, 34, 41, 43, 51, 64]
- **FLUX_WASTED**: 30 Flux lost at cap
- **OSCILLATING** @t77: 13 bounces starting tick 77
- files: [replay](replays/a01_h1_m0053.json), [trace](traces/a01_h1_m0053.txt), repro: `repro\a01_h1_m0053_t021.json`, `repro\a01_h1_m0053_t077.json`

### a05_h3_m0057: placed 4  |  arena `EXTREME_MANOR_05`  |  team seat 3  |  vs agentV2, agentV11_generalist, agentV3
- **RELAYS_LOST** @t38: 12 flipped at ticks [38, 48, 48, 53, 63, 67]
- **FLUX_WASTED**: 35 Flux lost at cap
- files: [replay](replays/a05_h3_m0057.json), [trace](traces/a05_h3_m0057.txt), repro: `repro\a05_h3_m0057_t038.json`

### a24_h0_m0050: placed 4  |  arena `generated_3`  |  team seat 0  |  vs agentV5, agentV2, agentV3
- **DIED_OUTSIDE_ZONE** @t149: BULWARK 12 at (4, 7) outside safe zone {'HUNTER': 1}
- **KILLED_BY_HUNTER** @t149: BULWARK 12 at (4, 7) {'HUNTER': 1}
- **DIED_SPLIT** @t149: BULWARK 12 at (4, 7), ally 11 tiles away
- **DIED_OUTSIDE_ZONE** @t159: BULWARK 12 at (6, 4) outside safe zone {'ZONE': 2}
- **DIED_SPLIT** @t159: BULWARK 12 at (6, 4), ally 12 tiles away
- **RELAYS_LOST** @t11: 14 flipped at ticks [11, 16, 44, 57, 67, 68]
- **FLUX_WASTED**: 24 Flux lost at cap
- **OSCILLATING** @t128: 8 bounces starting tick 128
- **PULSE_DAMAGE**: 2 hits, 4 dmg
- **ZONE_DAMAGE**: 6 hits, 12 dmg
- files: [replay](replays/a24_h0_m0050.json), [trace](traces/a24_h0_m0050.txt), repro: `repro\a24_h0_m0050_t011.json`, `repro\a24_h0_m0050_t128.json`, `repro\a24_h0_m0050_t149.json`, `repro\a24_h0_m0050_t159.json`

### a07_h1_m0033: placed 4  |  arena `EXTREME_MANOR_07`  |  team seat 1  |  vs agentV5, agentV9, agentV11_generalist
- **RELAYS_LOST** @t13: 15 flipped at ticks [13, 29, 34, 35, 35, 39]
- **FLUX_WASTED**: 19 Flux lost at cap
- files: [replay](replays/a07_h1_m0033.json), [trace](traces/a07_h1_m0033.txt), repro: `repro\a07_h1_m0033_t013.json`

### a05_h3_m0031: placed 4  |  arena `EXTREME_MANOR_05`  |  team seat 3  |  vs agentV4, agentV11_generalist, agentV10_hybrid_neural
- **DIED_OUTSIDE_ZONE** @t151: STRIDER 41 at (11, 5) outside safe zone {'HUNTER': 1, 'ZONE': 2}
- **KILLED_BY_HUNTER** @t151: STRIDER 41 at (11, 5) {'HUNTER': 1, 'ZONE': 2}
- **DIED_SPLIT** @t151: STRIDER 41 at (11, 5), ally 10 tiles away
- **DIED_OUTSIDE_ZONE** @t160: STRIDER 41 at (11, 16) outside safe zone {'ZONE': 2}
- **RELAYS_LOST** @t27: 12 flipped at ticks [27, 36, 46, 51, 57, 63]
- **FLUX_WASTED**: 34 Flux lost at cap
- **OSCILLATING** @t27: 18 bounces starting tick 27
- **ZONE_DAMAGE**: 4 hits, 8 dmg
- files: [replay](replays/a05_h3_m0031.json), [trace](traces/a05_h3_m0031.txt), repro: `repro\a05_h3_m0031_t027.json`, `repro\a05_h3_m0031_t151.json`, `repro\a05_h3_m0031_t160.json`

### a00_h2_m0026: placed 4  |  arena `EXTREME_MANOR_01`  |  team seat 2  |  vs agentV11_generalist, agentV4, agentV3
- **RELAYS_LOST** @t12: 18 flipped at ticks [12, 20, 35, 36, 37, 42]
- **FLUX_WASTED**: 28 Flux lost at cap
- **OSCILLATING** @t11: 17 bounces starting tick 11
- files: [replay](replays/a00_h2_m0026.json), [trace](traces/a00_h2_m0026.txt), repro: `repro\a00_h2_m0026_t011.json`, `repro\a00_h2_m0026_t012.json`

### a06_h0_m0058: placed 4  |  arena `EXTREME_MANOR_06`  |  team seat 0  |  vs agentV2, agentV3, agentV10_hybrid_neural
- **DIED_OUTSIDE_ZONE** @t157: STRIDER 11 at (7, 11) outside safe zone {'HUNTER': 1}
- **KILLED_BY_HUNTER** @t157: STRIDER 11 at (7, 11) {'HUNTER': 1}
- **RELAYS_LOST** @t17: 18 flipped at ticks [17, 18, 21, 25, 45, 60]
- **FLUX_WASTED**: 22 Flux lost at cap
- **BLOCKED_MOVES**: 24 failed MOVEs
- **ZONE_DAMAGE**: 4 hits, 8 dmg
- files: [replay](replays/a06_h0_m0058.json), [trace](traces/a06_h0_m0058.txt), repro: `repro\a06_h0_m0058_t017.json`, `repro\a06_h0_m0058_t157.json`

### a23_h1_m0023: placed 4  |  arena `generated_2`  |  team seat 1  |  vs agentV10_hybrid_neural, starter, agentV5
- **LOST_DUEL** @t115: STRIDER 21 at (6, 6) vs team ['2']
- **RELAYS_LOST** @t14: 11 flipped at ticks [14, 20, 29, 57, 66, 72]
- **FLUX_WASTED**: 22 Flux lost at cap
- files: [replay](replays/a23_h1_m0023.json), [trace](traces/a23_h1_m0023.txt), repro: `repro\a23_h1_m0023_t014.json`, `repro\a23_h1_m0023_t115.json`

### a24_h1_m0024: placed 4  |  arena `generated_3`  |  team seat 1  |  vs agentV4, agentV9, agentV10_hybrid_neural
- **DIED_OUTSIDE_ZONE** @t157: BULWARK 22 at (14, 11) outside safe zone {'HUNTER': 2}
- **KILLED_BY_HUNTER** @t157: BULWARK 22 at (14, 11) {'HUNTER': 2}
- **OUTNUMBERED** @t157: BULWARK 22 at (14, 11): 2 adjacent, killers ['H']
- **RELAYS_LOST** @t11: 19 flipped at ticks [11, 16, 21, 24, 32, 32]
- **FLUX_WASTED**: 24 Flux lost at cap
- **ZONE_DAMAGE**: 4 hits, 7 dmg
- files: [replay](replays/a24_h1_m0024.json), [trace](traces/a24_h1_m0024.txt), repro: `repro\a24_h1_m0024_t011.json`, `repro\a24_h1_m0024_t157.json`

### a01_h1_m0027: placed 4  |  arena `Hollow Manor - Basic`  |  team seat 1  |  vs agentV11_generalist, agentV5, agentV3
- **RELAYS_LOST** @t23: 16 flipped at ticks [23, 28, 30, 41, 43, 50]
- **RELAY_CONTESTED**: 52/126 owned relay-ticks contested
- **FLUX_WASTED**: 28 Flux lost at cap
- **OSCILLATING** @t43: 12 bounces starting tick 43
- files: [replay](replays/a01_h1_m0027.json), [trace](traces/a01_h1_m0027.txt), repro: `repro\a01_h1_m0027_t023.json`, `repro\a01_h1_m0027_t043.json`

### a06_h1_m0032: placed 4  |  arena `EXTREME_MANOR_06`  |  team seat 1  |  vs starter, agentV3, agentV2
- **DIED_OUTSIDE_ZONE** @t151: BULWARK 22 at (14, 6) outside safe zone {'HUNTER': 1, 'ZONE': 2}
- **KILLED_BY_HUNTER** @t151: BULWARK 22 at (14, 6) {'HUNTER': 1, 'ZONE': 2}
- **RELAYS_LOST** @t15: 8 flipped at ticks [15, 18, 31, 38, 43, 113]
- **RELAY_CONTESTED**: 46/112 owned relay-ticks contested
- **FLUX_WASTED**: 41 Flux lost at cap
- **OSCILLATING** @t31: 32 bounces starting tick 31
- **ZONE_DAMAGE**: 10 hits, 20 dmg
- files: [replay](replays/a06_h1_m0032.json), [trace](traces/a06_h1_m0032.txt), repro: `repro\a06_h1_m0032_t015.json`, `repro\a06_h1_m0032_t031.json`, `repro\a06_h1_m0032_t151.json`

### a21_h3_m0021: placed 4  |  arena `EXTREME-06-GAUNTLET`  |  team seat 3  |  vs agentV3, starter, agentV5
- **HERO_ELIMINATED** @t130: eliminated at tick 130
- **LOST_DUEL** @t75: BULWARK 42 at (7, 3) vs team ['0']
- **DIED_SPLIT** @t75: BULWARK 42 at (7, 3), ally 18 tiles away
- **LOST_DUEL** @t109: STRIDER 41 at (12, 14) vs team ['1']
- **DIED_SPLIT** @t109: STRIDER 41 at (12, 14), ally 14 tiles away
- **DIED_TO_PULSE** @t130: BULWARK 42 at (3, 5) stood in announced PULSE area {'PULSE': 1}
- **RELAYS_LOST** @t23: 9 flipped at ticks [23, 31, 38, 64, 72, 83]
- **FLUX_WASTED**: 14 Flux lost at cap
- **BLOCKED_MOVES**: 24 failed MOVEs
- files: [replay](replays/a21_h3_m0021.json), [trace](traces/a21_h3_m0021.txt), repro: `repro\a21_h3_m0021_t023.json`, `repro\a21_h3_m0021_t075.json`, `repro\a21_h3_m0021_t109.json`, `repro\a21_h3_m0021_t130.json`

### a07_h0_m0033: placed 4  |  arena `EXTREME_MANOR_07`  |  team seat 0  |  vs agentV5, agentV9, agentV11_generalist
- **HERO_ELIMINATED** @t146: eliminated at tick 146
- **KILLED_BY_HUNTER** @t108: BULWARK 12 at (5, 9) {'ATTACK': 2, 'HUNTER': 1}
- **OUTNUMBERED** @t108: BULWARK 12 at (5, 9): 2 adjacent, killers ['1', 'H']
- **DIED_LOW_FLUX** @t108: BULWARK 12 at (5, 9) with 0 Flux
- **KILLED_BY_HUNTER** @t113: STRIDER 11 at (5, 6) {'HUNTER': 2}
- **OUTNUMBERED** @t113: STRIDER 11 at (5, 6): 2 adjacent, killers ['H']
- **DIED_LOW_FLUX** @t113: STRIDER 11 at (5, 6) with 0 Flux
- **DIED_OUTSIDE_ZONE** @t146: BULWARK 12 at (4, 13) outside safe zone {'HUNTER': 1}
- **KILLED_BY_HUNTER** @t146: BULWARK 12 at (4, 13) {'HUNTER': 1}
- **RELAYS_LOST** @t15: 9 flipped at ticks [15, 25, 36, 49, 52, 70]
- **FLUX_WASTED**: 22 Flux lost at cap
- **ZONE_DAMAGE**: 4 hits, 8 dmg
- files: [replay](replays/a07_h0_m0033.json), [trace](traces/a07_h0_m0033.txt), repro: `repro\a07_h0_m0033_t015.json`, `repro\a07_h0_m0033_t108.json`, `repro\a07_h0_m0033_t113.json`, `repro\a07_h0_m0033_t146.json`

### a16_h2_m0042: placed 4  |  arena `EXTREME-01-CROSSFIRE`  |  team seat 2  |  vs agentV2, agentV3, agentV9
- **LOST_DUEL** @t42: BULWARK 32 at (16, 9) vs team ['1']
- **DIED_SPLIT** @t42: BULWARK 32 at (16, 9), ally 14 tiles away
- **RELAYS_LOST** @t31: 14 flipped at ticks [31, 32, 44, 48, 55, 65]
- **FLUX_WASTED**: 24 Flux lost at cap
- **OSCILLATING** @t6: 8 bounces starting tick 6
- files: [replay](replays/a16_h2_m0042.json), [trace](traces/a16_h2_m0042.txt), repro: `repro\a16_h2_m0042_t006.json`, `repro\a16_h2_m0042_t031.json`, `repro\a16_h2_m0042_t042.json`

### a05_h0_m0031: placed 4  |  arena `EXTREME_MANOR_05`  |  team seat 0  |  vs agentV4, agentV11_generalist, agentV10_hybrid_neural
- **RELAYS_LOST** @t10: 23 flipped at ticks [10, 17, 23, 26, 31, 32]
- **FLUX_WASTED**: 20 Flux lost at cap
- **OSCILLATING** @t44: 8 bounces starting tick 44
- files: [replay](replays/a05_h0_m0031.json), [trace](traces/a05_h0_m0031.txt), repro: `repro\a05_h0_m0031_t010.json`, `repro\a05_h0_m0031_t044.json`

### a07_h1_m0007: placed 4  |  arena `EXTREME_MANOR_07`  |  team seat 1  |  vs agentV11_generalist, agentV10_hybrid_neural, agentV4
- **DIED_OUTSIDE_ZONE** @t156: BULWARK 22 at (4, 11) outside safe zone {'HUNTER': 1, 'ZONE': 2}
- **KILLED_BY_HUNTER** @t156: BULWARK 22 at (4, 11) {'HUNTER': 1, 'ZONE': 2}
- **DIED_OUTSIDE_ZONE** @t158: STRIDER 21 at (10, 13) outside safe zone {'ZONE': 2}
- **RELAYS_LOST** @t15: 12 flipped at ticks [15, 32, 39, 42, 48, 55]
- **FLUX_WASTED**: 33 Flux lost at cap
- **BLOCKED_MOVES**: 28 failed MOVEs
- **ZONE_DAMAGE**: 7 hits, 14 dmg
- files: [replay](replays/a07_h1_m0007.json), [trace](traces/a07_h1_m0007.txt), repro: `repro\a07_h1_m0007_t015.json`, `repro\a07_h1_m0007_t156.json`, `repro\a07_h1_m0007_t158.json`

### a05_h1_m0031: placed 4  |  arena `EXTREME_MANOR_05`  |  team seat 1  |  vs agentV4, agentV11_generalist, agentV10_hybrid_neural
- **RELAYS_LOST** @t15: 17 flipped at ticks [15, 16, 26, 33, 36, 45]
- **FLUX_WASTED**: 31 Flux lost at cap
- **OSCILLATING** @t42: 16 bounces starting tick 42
- files: [replay](replays/a05_h1_m0031.json), [trace](traces/a05_h1_m0031.txt), repro: `repro\a05_h1_m0031_t015.json`, `repro\a05_h1_m0031_t042.json`

### a04_h2_m0030: placed 4  |  arena `EXTREME_MANOR_04`  |  team seat 2  |  vs agentV9, agentV3, agentV5
- **RELAYS_LOST** @t13: 15 flipped at ticks [13, 18, 24, 34, 44, 59]
- **FLUX_WASTED**: 22 Flux lost at cap
- **OSCILLATING** @t33: 11 bounces starting tick 33
- files: [replay](replays/a04_h2_m0030.json), [trace](traces/a04_h2_m0030.txt), repro: `repro\a04_h2_m0030_t013.json`, `repro\a04_h2_m0030_t033.json`

### a08_h0_m0034: placed 4  |  arena `EXTREME_MANOR_08`  |  team seat 0  |  vs agentV9, agentV11_generalist, agentV3
- **RELAYS_LOST** @t14: 16 flipped at ticks [14, 24, 31, 32, 43, 55]
- **FLUX_WASTED**: 27 Flux lost at cap
- **OSCILLATING** @t35: 10 bounces starting tick 35
- **PULSE_DAMAGE**: 2 hits, 4 dmg
- files: [replay](replays/a08_h0_m0034.json), [trace](traces/a08_h0_m0034.txt), repro: `repro\a08_h0_m0034_t014.json`, `repro\a08_h0_m0034_t035.json`

### a10_h1_m0010: placed 4  |  arena `Hollow Manor — Grand Foyer`  |  team seat 1  |  vs agentV5, agentV4, agentV10_hybrid_neural
- **HERO_ELIMINATED** @t156: eliminated at tick 156
- **KILLED_BY_HUNTER** @t147: STRIDER 21 at (7, 9) {'HUNTER': 2}
- **OUTNUMBERED** @t147: STRIDER 21 at (7, 9): 2 adjacent, killers ['H']
- **DIED_OUTSIDE_ZONE** @t156: STRIDER 21 at (12, 5) outside safe zone {'ZONE': 2}
- **KILLED_BY_HUNTER** @t156: BULWARK 22 at (7, 10) {'HUNTER': 2}
- **OUTNUMBERED** @t156: BULWARK 22 at (7, 10): 2 adjacent, killers ['H']
- **RELAYS_LOST** @t14: 11 flipped at ticks [14, 26, 47, 48, 58, 67]
- **FLUX_WASTED**: 30 Flux lost at cap
- **ZONE_DAMAGE**: 3 hits, 6 dmg
- files: [replay](replays/a10_h1_m0010.json), [trace](traces/a10_h1_m0010.txt), repro: `repro\a10_h1_m0010_t014.json`, `repro\a10_h1_m0010_t147.json`, `repro\a10_h1_m0010_t156.json`

### a24_h2_m0024: placed 4  |  arena `generated_3`  |  team seat 2  |  vs agentV4, agentV9, agentV10_hybrid_neural
- **RELAYS_LOST** @t11: 23 flipped at ticks [11, 19, 21, 27, 32, 36]
- **FLUX_WASTED**: 18 Flux lost at cap
- files: [replay](replays/a24_h2_m0024.json), [trace](traces/a24_h2_m0024.txt), repro: `repro\a24_h2_m0024_t011.json`

### a07_h3_m0033: placed 4  |  arena `EXTREME_MANOR_07`  |  team seat 3  |  vs agentV5, agentV9, agentV11_generalist
- **DIED_OUTSIDE_ZONE** @t149: BULWARK 42 at (6, 12) outside safe zone {'ZONE': 2}
- **DIED_OUTSIDE_ZONE** @t160: BULWARK 42 at (14, 16) outside safe zone {'ZONE': 2}
- **DIED_SPLIT** @t160: BULWARK 42 at (14, 16), ally 13 tiles away
- **RELAYS_LOST** @t21: 15 flipped at ticks [21, 21, 23, 28, 31, 43]
- **FLUX_WASTED**: 30 Flux lost at cap
- **OSCILLATING** @t21: 11 bounces starting tick 21
- **ZONE_DAMAGE**: 10 hits, 20 dmg
- files: [replay](replays/a07_h3_m0033.json), [trace](traces/a07_h3_m0033.txt), repro: `repro\a07_h3_m0033_t021.json`, `repro\a07_h3_m0033_t149.json`, `repro\a07_h3_m0033_t160.json`

### a23_h0_m0023: placed 4  |  arena `generated_2`  |  team seat 0  |  vs agentV10_hybrid_neural, starter, agentV5
- **HERO_ELIMINATED** @t153: eliminated at tick 153
- **DIED_OUTSIDE_ZONE** @t137: BULWARK 12 at (5, 15) outside safe zone {'HUNTER': 1, 'ZONE': 2}
- **KILLED_BY_HUNTER** @t137: BULWARK 12 at (5, 15) {'HUNTER': 1, 'ZONE': 2}
- **DIED_OUTSIDE_ZONE** @t148: BULWARK 12 at (7, 4) outside safe zone {'ZONE': 2}
- **DIED_SPLIT** @t148: BULWARK 12 at (7, 4), ally 10 tiles away
- **KILLED_BY_HUNTER** @t153: STRIDER 11 at (10, 12) {'HUNTER': 1}
- **RELAYS_LOST** @t15: 13 flipped at ticks [15, 26, 37, 39, 48, 53]
- **FLUX_WASTED**: 24 Flux lost at cap
- **PULSE_DAMAGE**: 2 hits, 4 dmg
- **ZONE_DAMAGE**: 6 hits, 12 dmg
- files: [replay](replays/a23_h0_m0023.json), [trace](traces/a23_h0_m0023.txt), repro: `repro\a23_h0_m0023_t015.json`, `repro\a23_h0_m0023_t137.json`, `repro\a23_h0_m0023_t148.json`, `repro\a23_h0_m0023_t153.json`

_...and 52 more in summary.json_
