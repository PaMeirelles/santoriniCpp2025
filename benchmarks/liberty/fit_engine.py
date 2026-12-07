"""Engine-faithful refit: climbers before quiets, killers on top, integer weights for score_moves."""
import sys, numpy as np
sys.argv = [sys.argv[0], "results/nodes_d8_feats.npz"]
exec(open("fit_order.py").read().split('base = -order.astype(float)')[0])
from scipy.optimize import minimize
E = np.clip(np.load("results/nodes_evalafter.npy"), -3000, 3000)
col = {n: i for i, n in enumerate(names)}
kill = X[:, col["killer"]] > 0
clim = X[:, col["climber"]] > 0
# baseline engine order is `order`; engine key for a candidate: climbers first, then killers, then score
def engine_key(score):
    return np.where(clim, 1e9, 0) + np.where(kill, 1e8, 0) + score

def report2(name, score):
    return report(name, engine_key(score) - order * 1e-7)

CHEAP = ["hs", "block", "dn", "fh", "th", "nb_h", "bh", "dome", "extra", "give_climb", "give_win", "dome_block",
         "b_near_ally", "b_near_enemy", "up_steps", "enemy_dist"]

def fit_cols(feats, with_eval=False):
    M = np.c_[X[:, [col[f] for f in feats]], E[:, None] / 100.0] if with_eval else X[:, [col[f] for f in feats]]
    mu_, sd_ = M.mean(0), M.std(0) + 1e-6
    Zs = (M - mu_) / sd_
    # train only within each loop group, as the engine does: a listwise loss per node over quiet
    # non-killer moves (the bulk); climbers keep their own order by the same score
    tr = cut_rel & ~test
    r = minimize(lambda w: loss_grad(w, Zs, tr, 1e-3), np.zeros(Zs.shape[1]), jac=True, method="L-BFGS-B",
                 options={"maxiter": 500})
    w_unit = r.x / sd_
    s = M @ w_unit
    return w_unit, s

report2("baseline (engine order)", -order.astype(float) * 0)
report2("fiesta score", X[:, col["base"]] * 800)
for label, feats, ev in [("cheap", CHEAP, False), ("cheap+eval", CHEAP, True), ("fiesta+eval", ["hs", "block", "dn"], True)]:
    w, s = fit_cols(feats, ev)
    report2(label, s)
    scale = 800.0 / w[feats.index("hs")]
    ints = {f: int(round(wi * scale)) for f, wi in zip(feats + (["eval/100"] if ev else []), w)}
    print("   integer weights (hs = 800):", ints)
