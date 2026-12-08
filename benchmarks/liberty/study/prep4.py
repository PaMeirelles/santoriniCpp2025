"""Join Liberty's game-position labels (features npz) with per-node info from the jsonl (ply, window, gods, phase).
Output: prep.npz in this folder. Rows = non-TT moves of sampled search nodes (depth 2-6 inside depth-8 searches)."""
import json, os, sys, numpy as np
LIB = "C:/santorini/worktrees/liberty/benchmarks/liberty"
HERE = os.path.dirname(os.path.abspath(__file__))
GODS = {**{str(i): i for i in range(10)}, "A": 10, "H": 11}
D = np.load(f"{LIB}/results/nodes_games_d8_feats4.npz")
node = D["node"]
lines = open(f"{LIB}/results/nodes_games_d8.jsonl").read().splitlines()
used = np.unique(node)
info = {}
for ni in used:
    r = json.loads(lines[ni])
    p = r["pos"]
    h = [int(p[2 * i]) for i in range(25)]
    turn = p[50]
    g0, g1 = GODS[p[51]], GODS[p[52]]
    mover, opp = (g0, g1) if turn == "0" else (g1, g0)
    ms = r["m"]
    tt = ms[0] if ms and ms[0][0] == 0 else None
    info[ni] = (r["d"], r["a"], r["b"], r["ply"], mover, opp, sum(min(x, 3) for x in h), sum(x == 4 for x in h),
                -1 if tt is None else tt[10], r["root"])
starts = np.flatnonzero(np.r_[True, node[1:] != node[:-1]])
nn = len(starts)
cols = ["d", "a", "b", "ply", "mover", "opp", "blocks", "domes", "ttcut", "root"]
arr = np.array([info[node[s]] for s in starts], dtype=np.int64)
out = {k: D[k] for k in D.files}
for i, c in enumerate(cols):
    out["n_" + c] = arr[:, i]
out["n_line"] = node[starts]
np.savez(os.path.join(HERE, "prep4.npz"), **out)
pv = (arr[:, 2] - arr[:, 1]) > 1
print(nn, "nodes,", len(node), "rows; PV-window nodes", pv.sum(), "; ply range", arr[:, 3].min(), arr[:, 3].max())
