# Liberty feature study (2026-12-08)

Scripts and logs in this folder. Data: the game-position labels (`results/nodes_games_d8.jsonl`, 20,513 nodes, 2.5 million moves), 5-fold cross-validation over root positions unless stated. "Cut-relevant" nodes are those where the TT move is missing or fails and at least one move cuts (4,231 nodes). Loss changes are in milli-nats per cut-relevant node; positive means the term helps. Knight is Davi 9.0.0 (`knight.py` ports its input encoding to Python and batches it on the GPU; checked against the exe, worst prior difference 0.0007). `prep.py` must run first (writes `prep.npz`, about 500 MB), then `krun.py` for `knight_rows.npz`.

## Summary

The slim screen did not contradict the offline numbers. Where the engine uses the fitted score (depth four and up), Fiesta's order finds the first cutting move at place 16 on average; the first fitted orders brought that to about 10 and were worth 11 to 20 Elo against Fiesta. That is roughly 3 Elo per place. Slim with the shared distance term is one place better than the 16-term list it was screened against (the v4 list has the same weights as mlist_d4), so the expected gain was about 3 Elo against a screen standard error of about 12. It measured plus 3. Slim without the distance term is half a place better offline and measured minus 17, one and a half standard errors from expectation. No screen of a few hundred pairs could have separated these.

Five things are wrong or wasteful, largest first.

1. Swap and push moves are scored as if the enemy were still on its old square, in the engine (`liberty_order_score` reads the enemy squares before the move) and in `features.py`. For Apollo and Minotaur the distance term always sees distance zero after a swap or push, a spurious approach bonus, and give-climb, build-near-enemy, up-steps and the wall terms look at the wrong square. With the real square, the held-out fit improves by 24 overall, 104 for Minotaur movers and 43 for Apollo movers. That is as large as the whole distance term. The Minotaur push weight rises from 1.3 to 2.2 nats and give-climb from minus 1.2 to minus 1.7 once the noise is gone.
2. The training nodes do not match where the score is used. 59 percent of them are depth two or three, where the engine keeps Fiesta's order. Training on depth four and up improves the fit there by 22 and at the root and first ply by 58. Labels also stop at depth six while games search to about ten.
3. Killers on top take the slots LMR protects. At 63 percent of the relevant deep nodes at least one killer is legal; the fitted favourite reaches one of the two unreduced slots in 68 percent of nodes, against 78 percent with the fitted killer bonus that merged_d4 used.
4. Winning moves score 650,000, below the killers' 700,000 to 900,000, in the merged list. When a win is available and the TT move is not it (0.6 percent of deep nodes), the engine first searches 0.7 killers on average, and at least one in 48 percent of those nodes. Fiesta and merged_d4 search none. Small, but free to fix.
5. The rare cells of the height table (moves from level three, the two-level jumps) mostly learned winning moves, which the engine scores separately anyway. What is left applies to rare non-winning moves with odd values: stepping from level three to the ground gets plus 7 nats in the all-depth fit, while Knight gives it about zero.

On the features themselves: every term of the slim set makes Santorini sense and Knight agrees with its sign. Three power terms are trash (Artemis, Demeter, Prometheus). Build-near-enemy is the best single addition (plus 32; Knight agrees); the 16-term list carried it at a weight of 8, effectively zero, so it was never really used. Own-threat creation, the enemy's up-steps and the enemy's mobility come next, but each of them hurts Pan movers.

The largest finding is the headroom. On the same cut labels at depth four and up, Knight's policy puts a cutting move first 55 percent of the time and the first cutter at place 3.7. The best linear set I could build gets 32 percent and place 9.3, or 40 percent and 8.5 with killers on top. Fitting the same linear terms to Knight's policy instead of the cut labels does not help (place 11), so the terms are the limit, not the labels. Most of Knight's edge is in the build: Knight's walk prior with the linear build order reaches only 38.5 percent. Feature pruning and refitting are worth fractions of a place, a few Elo at most.

## 1. Why games and offline runs can disagree

- Noise against conversion, as above: about 3 Elo per place at depth four and up, screens with a standard error of 12.
- Saved nodes barely become depth. The realistic-budget ablation found every fitted variant reaching the same depth as Fiesta (9.9 to 10.0 against 10.03) while running slower per node, and the engine throws away an unfinished iteration. The cut metric measures node savings, so it predicts little. The game gain must come mostly from which moves get a full-depth search under LMR, which the cut metric sees only in part.
- The fit is trained where it is not used (depth two and three) and not where it is used most (depth seven and up).
- The labelled nodes come from Fiesta's tree, not from the tree the fitted engine actually visits.
- The offline keys model killers from Fiesta's search and ignore the win-below-killers order.
- The swap/push bug and the Atlas duplicate dome (below) make some matchups behave differently from the average.

## 2. What Knight says

- All eleven common terms agree in sign with the cut labels: block, centrality, build height, give-climb, give-win, dome-block, build-near-ally, up-steps, both wall-climb terms and the distance change. The cut-label weights are 1.5 to 3 times larger, as expected from sharp labels against a soft policy.
- Removing each term under the Knight target: the height table costs 563, power terms 40, dome-block 35, Fiesta's block score 35, wall-climb from level one 28, build height 25, distance 25, the Hermes power 21, centrality 20, the Atlas dome 14, give-climb 12, wall-climb from the ground 12, up-steps 12. Knight values Fiesta's block score far more than the cut labels do (35 against 7) and up-steps far less (12 against 52).
- Additions under the Knight target: enemy mobility 11, own threats 9, enemy up-steps 7, build height before the build 6, enemy level steps 6, build-near-enemy 5, reducing enemy threats 4, the two-step-threat dome 4.
- Disagreements: the prophylactic dome of an enemy two-step threat (cut labels minus 1.2 nats, Knight plus 0.8; most likely the short horizon of the labels), the Artemis and Demeter power terms, the end distance, and the rare height cells. All small.
- Knight's value after the move likes body blocking (plus 0.15 per occupied climb square, plus 0.10 for the net term) although its policy is indifferent. It also rates giving the enemy a win at minus 0.18, blocking a win with a dome at plus 0.19, each threat the move leaves the enemy at minus 0.56 (so removing one is worth as much), and a Minotaur push at plus 0.16.

## 3. Does each term make sense? Verdicts

Keep, strong and sensible, Knight agrees:
- Height table, common cells (0 to 1, 1 to 2, staying on 1 or 2, stepping down). Removing it costs 578; replacing it with Fiesta's single height score costs 79.
- Dome-block (dome a level three next to an enemy on level two): 63. Blocking a win.
- Up-steps (climbs available from the destination): 52, though only 8 at the root.
- Wall-climb from level one (take a 1 to 2 step from an enemy): 38, 54 at depth four and up, 126 against Pan.
- Distance change toward the nearest enemy: 30, 36 deep, 48 at the root; plus 20 Elo in games (standard error 12). Fix swap and push first.
- Give-climb (build gives an enemy a climb): 29, 67 at the root. Fix swap and push first.
- Wall-climb from the ground: 19, 29 deep.
- Build height after the build: 18, but only 5 deep.
- Centrality gain: 17; 59 in the opening, 3 late. Sensible: the centre matters early.
- Atlas dome power (negative: domes are usually wasted unless blocking): 8 by cut labels, 14 by Knight.
- Hermes second-walk power (negative): 4 by cut labels, 21 by Knight.

Keep but weak, or check:
- Give-win: 4. A subset of give-climb, so little is left once give-climb is in. Sensible, cheap.
- Build-near-ally: 4, Knight zero; only Artemis gains (16).
- Hephaestus and Minotaur power: 5 and 4; Minotaur's rises by two thirds once the push bug is fixed.
- Fiesta's block score: 7 overall but harmful deep (minus 3) and at the root (minus 14), harmful for Athena (minus 22, standard error 13); Knight rates it 35. It overlaps build-near-enemy; re-check it after that term returns.

Trash:
- Artemis power (0.4; signs disagree), Demeter power (0.1; minus 20 at the root; signs disagree), Prometheus power (removing it helps by 0.6).
- The rare height cells: set them to zero, or train without winning moves.
- Redundant with the current set (no gain when added): Fiesta's height score, from and to heights, build height before the build, dome and extra-build flags, the jump and swap/push flags, the climber flag, enemy threats after the move, own mobility, end distance, distance before the move, occupy-ground-step and vacate-level-two-step.

Add:
- Build-near-enemy: plus 32 (standard error 6), Knight plus 5. "Do not build next to the enemy unless it walls or blocks" is sound play.
- Own threat creation (a worker on level two next to a free level three): plus 27 to 36, Knight plus 9. Hurts Pan movers (minus 56, standard error 20) and the opening (minus 44). Needs engine code.
- Enemy up-steps after the full turn: plus 13 to 25, Knight plus 7. Hurts against Minotaur and for Pan. Needs engine code, and the body-blocking fit found it moves the first cutter later.
- Enemy mobility change: plus 10 to 14, Knight plus 11, the strongest Knight support of any addition. Hurts Apollo (minus 27) and Pan (minus 13).

Disputed: the two-step-threat dome (labels against Knight), the body-blocking terms (cut labels small, Knight's value positive, policy indifferent; the body ladder is the right test), vacate-ground-step (plus 6 to 9, Knight plus 2).

## 4. Root against interior nodes

- At the root and first ply the strategic terms gain weight: give-climb 67 (29 overall), distance 48, own threats 46, build-near-enemy 41, wall-climb from the ground 38, build-near-ally 15. The tactical terms lose it: height table 208 (578), dome-block 25 (63), up-steps 8 (52). Fiesta's block score and the Demeter power are harmful there.
- Deeper nodes in general favour the wall terms and the distance change and care less about the height table, build height and the block score.
- Training only on depth four and up gives plus 58 at the root and first ply.
- The fitted orders move Knight's favourite root move from place 16 to place 9, but rarely into the two protected slots, so at the root it is usually still searched reduced. The root is one node per iteration: an expensive order there (previous-iteration results, or Knight) costs nothing.

## 5 and 6. Gods and matchups

- Offline, the fitted order beats Fiesta's for every mover god and every opponent checked; the smallest margins are Athena movers and games against Apollo.
- Single terms hurt single gods: give-climb for Minotaur (minus 39, standard error 15; the push bug, since fixing it gains 104), the block score for Athena, own threats for Pan, enemy mobility for Apollo and Pan. The distance term does nothing for Pan, Prometheus and Hephaestus and helps Atlas (51), Demeter (66), Apollo (48), Artemis (45) and Hermes (39).
- Per-god refits would gain most for Pan (131, from only 46 test nodes), Prometheus (127) and Demeter (101); Atlas, Apollo and Hephaestus lose from overfitting. Sign flips: Minotaur give-climb (the bug), Demeter centrality and ground walls, Prometheus build-near-ally.
- Games: fitted against Fiesta over 1,313 pairs scored 52.9 percent (plus 20 Elo, standard error 6), 278 sweeps to 203 with 832 splits; most gods gain (Minotaur plus 9 percent, Prometheus plus 8), Pan loses 5 percent (Pan against Pan 31 percent over 13 pairs), and the matchup spread is beyond chance (p 0.001). In the slim screen, slim without distance lost most with Atlas (minus 17 percent) and Apollo (minus 14), consistent with the distance term being worth 51 for Atlas movers offline.
- So yes: good on average and bad in a few places. Offline the clear cases are Minotaur and Apollo (the bug) and Pan (the candidate additions). The game evidence on Pan is thin.

## Recommendations

1. Engine fixes, no refit: enemy squares after a swap or push in `liberty_order_score` (and `features.py`); winning moves above killers in fitted mode; drop the duplicate Atlas dome on level three, or exempt it from the dome penalty.
2. Refit: depth four and up only (deeper labels if affordable), winning moves out of the training rows, the three trash power terms out, rare height cells at zero, build-near-enemy in. Fix plus the four additions, trained deep: loss at depth four and up from 2.288 to 2.182, first cutter from place 8.9 to 8.5 with killers on top.
3. Killers: the fitted bonus instead of on top.
4. Testing: these refinements are worth one to three Elo in total, which no screen of a few hundred pairs can resolve. Bundle the fixes into one candidate and screen it where the effect concentrates (Minotaur and Apollo matchups), or use a lower-noise proxy such as Knight's value of the move each variant chooses at a fixed node budget. An outside judge avoids the reference bias the 4x self-reference ablation ran into.
5. Where the room is: the build choice. Either richer build terms, or a learned scorer used only where it is affordable (the root and the first plies).
