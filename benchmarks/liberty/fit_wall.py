"""Walling features probe: merged list, killers on top (the mlist_d4 structure), nodes at depth >= 4."""
import sys, numpy as np
sys.argv = [sys.argv[0], "results/nodes_d8_feats2.npz"]
exec(open("fit_order.py").read().split('base = -order.astype(float)')[0])
from scipy.optimize import minimize
col = {n: i for i, n in enumerate(names)}
kill = X[:, col["killer"]] > 0
deep = nd >= 4
cut_rel = cut_rel & deep
all_node = all_node & deep
key = lambda s: np.where(kill, 1e8, 0) + s - order * 1e-7
CHEAP = ["hs", "block", "dn", "fh", "th", "nb_h", "bh", "dome", "extra", "give_climb", "give_win", "dome_block",
         "b_near_ally", "b_near_enemy", "up_steps", "enemy_dist"]
NEW = ["wall_climb_h0", "wall_climb_h1", "wall_threat2"]

def fit(feats):
    M = X[:, [col[f] for f in feats]]
    mu_, sd_ = M.mean(0), M.std(0) + 1e-6
    Zs = (M - mu_) / sd_
    r = minimize(lambda w: loss_grad(w, Zs, cut_rel & ~test, 1e-3), np.zeros(len(feats)), jac=True,
                 method="L-BFGS-B", options={"maxiter": 500})
    w = r.x / sd_
    return w, M @ w

report("fiesta order", -order.astype(float))
sets = [("cheap", CHEAP)] + [(f"cheap + {f}", CHEAP + [f]) for f in NEW] + [("cheap + all walls", CHEAP + NEW)]
for label, F in sets:
    w, s = fit(F)
    report(label, key(s))
    ref = np.max(np.abs(w))
    print("   ", {f: round(float(wi / ref * 1000)) for f, wi in zip(F, w) if f in NEW or f in ("hs", "dome_block", "give_climb")})
