# Liberty: node-local refutation memory (study on Fiesta 19.0.0)

Idea: after a sibling move fails to raise alpha, push down the untried siblings that share a feature with it: the same worker and destination (`liberty_ft`), the same destination (`liberty_to`), the same worker (`liberty_from`) or the same build square (`liberty_build`). Weights are in move-ordering score units (one HEIGHT_SCORING step is 800) and are set with `setoption`; all zero reproduces Fiesta exactly (checked against a master build, same total nodes and moves). `liberty_independent=1` counts every searched move, `liberty_margin` counts only clear failures.

`probe.exe search D [k=v ...]` searches each position to fixed depth and prints nodes plus cutoff ordinals. `probe.exe label D` samples cutoff nodes that had a failed sibling and searches every move there against the node's beta (null window, depth-1), writing one JSON line per node. `analyze_labels.py` tests the premise and simulates the policies on those labels.

Positions: the 600 midgame positions of benchmarks/nullmove.

Depth-8 search bench (all 600 positions, `sweep.py`): no setting saved nodes. Worker+destination 800: geometric +2.7% nodes; destination 800: +4.5%; worker 400: +0.2%; build 400: +4.7%; worker+destination 800 independent of result: +4.0%. The cutoff ordinal barely moved (2.08 baseline, 1.98 at best) because about 85% of cutoffs already come from the first move. The reordering as written also costs about 60% more time per node (quadratic re-picking).

Oracle labels at depth 8 (7,325 cutoff nodes with a failed sibling, `results/labels_d8.jsonl`): the premise is backwards for destinations. An untried move that shares the failed move's worker and destination cuts 13.2% of the time against 7.4% for the rest (per-node average); the same destination 12.4% against 7.1%. The signals that do point down are the build square (7.2% against 8.9%) and the worker (7.9% against 10.8%). When a walk plus build fails, the build was usually the problem, not the walk. Simulating the policies on the labels moves the mean index of the first cutter from 14.4 to 13.6 at best, and boosting the same destination makes it worse.

The larger signal: in these nodes the first move that can cut sits around position 14 on average under the static order, so the static order score itself, not node-local memory, is where the room is.
