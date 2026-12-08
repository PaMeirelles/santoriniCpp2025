"""Knight on every move of Liberty's labelled nodes: log full-move prior, log move-phase prior, value after
the move (mover's view), plus the node's own value. Rows aligned with the features npz (TT move dropped)."""
import json, sys, time, numpy as np
import knight as K
LINES = open("C:/santorini/worktrees/liberty/benchmarks/liberty/results/nodes_games_d8.jsonl").read().splitlines()
D = np.load("prep.npz")
node = D["node"]
used = np.unique(node)
lp_all, lm_all, va_all, kin_all = [], [], [], []
nval = np.zeros(len(used), np.float32)
t0 = time.time()
CH = 300
for c in range(0, len(used), CH):
    B = K.Batch(); parts = []
    for ni in used[c:c + CH]:
        r = json.loads(LINES[ni])
        moves = [tuple(m[2:10]) for m in r["m"]]
        h, g, b, turn, gods, ath = K.parse(r["pos"])
        own, opp = (g, b) if turn == 1 else (b, g)
        god = gods[0] if turn == 1 else gods[1]
        root = B.add(h, own, opp, turn, gods, ath, 3 if god == K.PROMETHEUS else 0)
        parts.append((r, K.node_states(r["pos"], moves, B), root))
    P, V = B.eval()
    for k, (r, out, root) in enumerate(parts):
        lp, lm, va = K.full_priors(out, P, V)
        keep = np.array([m[0] != 0 for m in r["m"]])
        lp_all.append(lp[keep]); lm_all.append(lm[keep]); va_all.append(va[keep])
        nval[c + k] = V[root]
    if c % 3000 == 0:
        print(c, len(B.rows), "states", round(time.time() - t0, 1), "s", flush=True)
lp = np.concatenate(lp_all); lm = np.concatenate(lm_all); va = np.concatenate(va_all)
assert len(lp) == len(node), (len(lp), len(node))
np.savez("knight_rows.npz", lp=lp.astype(np.float32), lm=lm.astype(np.float32), va=va.astype(np.float32), nval=nval)
print("done", len(lp), "rows", round(time.time() - t0, 1), "s")
