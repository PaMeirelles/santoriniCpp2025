# Paladini 15 Kimura: null-move study on Solar

Question: is null-move pruning behind Solar's aspiration instability (the root fails low and
then high at the same depth, i.e. the lower bound ends above the upper bound)?

`go ... instab` prints `info aspflips N aspretries M` (flips = depths where both happened).

## Offline bench

`positions.txt`: 600 midgame positions (every 3rd ply) from Solar-vs-Dusk node-match games
(`make_positions.py`). `instab.py EXE 500000 OUT`: fresh process per position, `go maxnodes 500000`.

| Build | Null move | Flips | Positions with a flip | Avg depth | Same move as Solar |
|---|---|---|---|---|---|
| Solar 14.0.0 (`inst_null0`) | on, R from ply | 478 | 242 | 8.05 | 600 |
| Kimura 15.0.0 (`inst_null1`) | off | 379 | 217 | 8.14 | 494 |
| Kimura 15.1.0 (`inst_null2`) | from ply 2 | 438 | 239 | 8.08 | 547 |
| mobility >= 4 (`inst_null3`, not released) | mobility guard | 449 | 234 | 8.05 | 590 |
| Kimura 15.2.0 (`inst_null3m6`) | mobility >= 6 | 411 | - | 8.05 | 577 |
| Kimura 15.3.0 (`inst_nullRdepth`) | R from depth | 538 | 250 | 8.18 | 512 |

Mobility counts worker destinations, not generated moves, so build-option gods (Demeter,
Hephaestus, Atlas, Prometheus) are not over-counted; Apollo/Minotaur may enter opponent squares.

Null move explains only ~20% of the flips; Minotaur and Apollo positions flip most either way.

## Node matches vs Solar 14.0.0 (blitz11-60s p50 budgets)

- 3-variant match, `glub61-balanced100`, 130 games each: no null +21, ply>=2 +5, mobility>=6 -17 (all noise).
- Kimura 15.0.0, `glub61-balanced24x100`, stopped by choice; with the 130 earlier games
  ~400 games, +37 Elo per game; per start pair (both colours) 39 Kimura 2-0, 152 splits,
  13 Solar 2-0 ≈ +45 Elo [+21, +68]. Gain spread over 8 of 10 gods.

Parity: `par_null0`/`par_rel` (NULL_MODE 0 = released Solar, 40/40), `par_k1500` (CMake source
rebuild = played 15.0.0 exe, 40/40). MinGW exes embed a timestamp, so rebuilds differ in hash only.
