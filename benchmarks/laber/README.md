# Laber: Apollo swap credit in static eval

Laber is a candidate for Paladini 18 built on Fury 17.0.0. Its builds were first
labelled `Paladini_17.0.1_Fury` (now `Paladini_18.0.0_Laber`) and
`Paladini_17.0.2_Fury` (now `Paladini_18.0.1_Laber`). Game logs written before the
rename carry the old labels; import them with
`--rename Paladini_17.0.1_Fury=Paladini_18.0.0_Laber --rename Paladini_17.0.2_Fury=Paladini_18.0.1_Laber`.

Fury scores the four workers on the current board. Apollo can claim a better
adjacent square by swapping, so the candidate shifts a fraction of the worker
score gap from the target to Apollo before combining each side's worker scores.
It uses the largest legal favorable gap and credits a single exchange. The
checks cover adjacency, height and an available build square. Old Apollo can
swap uphill one level unless Athena restricts that turn. Pan keeps its own drop
bonus. In Apollo mirrors the side to move gets the first opportunity.

The feature computes no child positions, generates no moves and runs no search.
The waiting-side and moving-side percentages can be set independently with
`apollo_swap_waiting` and `apollo_swap_stm` for diagnostic sweeps.

## Build provenance

Both candidates were built from
`81e09806092296580742433a8af3afb3f03e6add` using MinGW GCC 14.2.0,
`-std=c++20 -O3 -DNDEBUG -DNULL_MODE=1 -DDUSK_NEXT_DEPTH_TENTHS=15`.
The 75% build also sets `-DFURY_APOLLO_SWAP_PERCENT=75`.

| Build | Swap credit | Executable SHA-256 |
| --- | ---: | --- |
| Fury 17.0.0 release, `ce7af24` | 0% | `a9b9e74f7058c26313475de5b2962597dd0f22f1bc6ed6e489f3789014cec0c0` |
| Laber 18.0.0 | 50% | `8b74d52d86f61b1581aca8fce5cb1ec49e4d33225070884715c4d8e5ac4a368b` |
| Laber 18.0.1 | 75% | `c611c06df39e9fd3b48348b756cfd6f6fe1737367deba3348b871d22c16a2886` |
| Fury 17.0.0 diagnostic control, `e5d009a` | 0% | `07fff7aba73d2c8cfe4889d37b30e5f33706a9b280a71d02866ddd33e6528ef8` |

## Match 291487, ply 26

Hermes to move against Apollo. After C4–C3, Apollo can swap D4–C3 at
the same height. Fury's climber-only quiescence omits that reply.

| Swap credit | Root static | Root qsearch | C4–C3, build D3, static from Hermes's side |
| --- | ---: | ---: | ---: |
| 0% | +33 | +1,340 | +1,357 |
| 25% | +33 | +715 | +725 |
| 50% | +33 | +274 | +90 |
| 75% | +33 | +274 | −542 |
| 100% | +33 | +274 | −1,175 |

Fury 17.0.0 chose C4–C3 at depths 1 and 2. Both Laber builds chose C4–B5 at
those depths. All three chose C4–C3 at depth 8 and C4–B5 at depth 12. The
feature addresses the shallow evaluation spike. Deeper search still compares
actual continuations.

## Replay validation

Every sample was deduplicated under all eight square symmetries, preserving
heights, worker ownership, gods, turn and Athena's flag. Scores were mapped to
win probabilities with baseline logistic scales fit on four game folds and
tested on the remaining fold. Each variant used the same scales as the baseline.

| Credit, moving/waiting | Fury self-play qsearch log loss, 13,870 positions from 817 games | Apollo–Hermes archive qsearch log loss, 5,915 positions from 372 games |
| --- | ---: | ---: |
| 0% / 0% | 0.4577 | 0.4555 |
| 25% / 25% | 0.4302 | 0.4125 |
| 50% / 50% | 0.4106 | 0.3784 |
| 75% / 75% | 0.4021 | 0.3553 |
| 100% / 100% | 0.4046 | 0.3400 |
| 50% / 0% | 0.4214 | 0.3901 |
| 50% / 25% | 0.4153 | 0.3838 |

The 0% diagnostic setting matched Fury 17.0.0 for static and quiescence scores
and quiescence nodes. The 3,000 non-Apollo controls also matched. All three
added regression tests passed. The full suite passed 82 of 83. The baseline
reproduced the same existing trapped-worker test failure, which expects −281
and evaluates to −251.

The 50% build took about 12–15% more time per static evaluation on the two
Apollo replay sets, from roughly 205–208 ns to 231–238 ns per evaluation.
Non-Apollo evaluation time stayed within timing noise. Across 160 Apollo
depth-6 searches, the 50% build took 2.62 s versus 2.49 s and visited 10.52M
total nodes versus 9.95M. This small timing run measures total search cost,
including any change in the tree.

## Playing tests

The mediator's offline node-budget runner used the p50 profile derived from
Blitz 60-second games. Each start was played with both engine assignments.
There were three symmetry-distinct starts per ordered modern Apollo matchup
in the initial test. This covers 19 ordered matchups, including the Apollo
mirror. The node scale was 0.01 with a 15,000-node floor and eight workers.
Game records were written locally because the PostgreSQL connection timed out.

| Candidate vs Fury 17.0.0 | Wins / games | Score | As Apollo | Against Apollo | Apollo mirror | Exact paired two-sided p |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Laber 18.0.0 | 66 / 114 | 57.9% | 31 / 54 | 30 / 54 | 5 / 6 | 0.0784 |
| Laber 18.0.1 | 70 / 114 | 61.4% | 28 / 54 | 37 / 54 | 5 / 6 | 0.0146 |

The 75% candidate then won 21 of 38 games on one fresh symmetry-distinct
start per ordered matchup, with no overlap with the initial set. The node
scale was 0.05 with a 75,000-node floor and eight workers. It won 11/18 as
Apollo, 9/18 against Apollo and 1/2 in mirrors. The paired two-sided p was 0.50.
The initial games favor 75%. The follow-up is too small to establish an
improvement at its budget, and both candidates remain on the experiment branch.

The [initial starts](apollo-modern-57.txt), [follow-up starts](apollo-modern-19-holdout.txt),
[initial replays](apollo-games.jsonl) and [follow-up replays](apollo-games-holdout.jsonl)
are recorded here.

The initial start set SHA-256 is
`72c3ba9d24192d14e37b31aeef510fec6aa733d24d5cc2900f6c460d5b3ca2f9`.
The initial replay log SHA-256 is
`2100d1dbd2ba71a028f47871e8ea182eb658a7301c3f458515feca0dd9c775f0`.
The follow-up start set SHA-256 is
`5c7d489c1ca906e41ad6e3944d5c83cf859aa60fdaE10f6522e0cadf2540e27b`.
The follow-up replay log SHA-256 is
`2245840739167aa5e68efc332566ea08a1fb870f841261329ad1f3fca175aee7`.

## Release: Paladini 18.0.1 Laber (2026-12-06)

Round robin of swap credit 0/50/63/75/100% (setoption apollo_swap_stm/waiting on the 18.0.1 exe,
`tuning/spsa/runs/rr_laber3..6`, bis8-apollo-balanced24-quick, p50 blitz11-60s node budgets),
pooled 504 pairs over 68 starts, Elo vs 0% with 90% start-bootstrap intervals: 50% +57 [+30, +87],
63% +63 [+21, +106], 75% +78 [+41, +120], 100% +55 [+19, +95]; parabola vertex ~73%.

Confirmation node match, Paladini_18.0.1_Laber vs Paladini_17.0.0_Fury on all 456 starts of
bis8-apollo-balanced24-quick (same budgets), released at 503 games / 251 start pairs: pairs won 73,
lost 35, split 143, +53 Elo [+29, +77] per pair (Apollo games only; non-Apollo games are identical
to Fury). On the 212 starts not used by the round robin: +44 [+20, +70]. Apollo mirrors (14 pairs)
even. Games: santoriniMediator/logs/nodematch/laber1801-vs-fury1700-bis8Aquick.jsonl.

The source default is now 75% (`FURY_APOLLO_SWAP_PERCENT`), credit also in Apollo mirrors; a default
build searches identically (same nodes and moves) to the tested exe.
