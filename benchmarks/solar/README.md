# Paladini 14.0.0 Solar: node replay against Dusk 13.0.0

Solar is Dusk 13.0.0 (`0efa005`) with two changes. `position` no longer clears the transposition table, and mate scores are stored relative to the node. The mediator starts a fresh engine process per game, so entries never cross games. The table size is unchanged at 2^22 entries (256 MB).

## Method

`replay_speed.py` replays 12 complete Blitz Debug.1 self-play games: 333 turns, one game per god matchup, with all positions D4-distinct. As in `client/controller.py`, each engine gets one process per colour for the whole game and receives `position`, `isready` and `go` in game order. Each turn searches to the realistic depth for its matchup and phase: p25 from the Spires depth table, with a floor of 6. Speed is measured as cumulative nodes (`info totalnodes`: every iteration, aspiration retry and aborted depth), so machine load does not affect it. The control is Dusk built with the same compiler command plus the same diagnostic output (branch `dusk-13.0.0-totalnodes`).

A first run at p50 depths was abandoned because single fixed-depth searches ran for over 6 minutes.

Parity at depth 6 on 24 positions, each with a fresh process: the control and Solar both match archived Dusk 13.0.0 (`73186cc2…`) on move, score and node count on 24/24.

## Results

| Own move | Turns | Dusk nodes | Solar nodes | Solar/Dusk |
| --- | ---: | ---: | ---: | ---: |
| 1 (both tables empty) | 24 | 224,010,927 | 224,010,927 | 1.000 |
| 2 | 24 | 1,878,589,501 | 1,392,856,021 | 0.741 |
| 3–5 | 71 | 145,095,602 | 131,796,478 | 0.908 |
| 6–10 | 98 | 366,304,133 | 296,889,447 | 0.810 |
| 11–15 | 74 | 47,538,481 | 41,759,271 | 0.878 |
| 16+ | 42 | 1,938,336 | 1,663,060 | 0.858 |

- **All turns:** Solar used 0.784× Dusk's nodes. One game (match 243627, 9 turns) holds 1.77 of the 2.66 billion Dusk nodes, so this headline and the move-2 row mostly reflect that game.
- **Own move 3 and later:** 0.842× over 285 turns. A game-level bootstrap 95% interval is 0.80–0.89.
- **Per game:** ratios range from 0.730 to 1.022, with a median of about 0.90. Two games used slightly more nodes with Solar.
- **Per turn:** Solar used fewer nodes on 216 turns, more on 66 and the same on 51. The same move was chosen on 257/333 turns and the same score on 205/333. Carried entries come from deeper searches, so bounds, aspiration windows and ordering change in both directions.

At a fixed depth, the carried table mostly saves the early iterations up to two plies below the target, plus ordering from stored best moves. In a real clock game Solar would spend the saved nodes on deeper search instead. This benchmark does not measure strength.
