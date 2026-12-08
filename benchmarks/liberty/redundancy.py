"""Redundancy study of the fitted move-score features (user's flags: 1/5, 7, 2 vs 8/9/10/16, 11, 15).
Within-node statistics (ordering only compares moves of one node). Fits: merged list, killers on top,
held-out roots; reports held-out listwise loss (lower = better) and first-cutter metrics."""
import sys, numpy as np
import os
sys.argv = [sys.argv[0], os.environ.get("LIBERTY_NPZ", "results/nodes_d8_feats2.npz")]
exec(open("fit_order.py").read().split('base = -order.astype(float)')[0])
from scipy.optimize import minimize
col = {n: i for i, n in enumerate(names)}
kill = X[:, col["killer"]] > 0
key = lambda s: np.where(kill, 1e8, 0) + s - order * 1e-7
F = lambda f: X[:, col[f]].astype(float)
qmask = ~kill                                   # killers sit on top; the score orders the rest

def within(v):   # subtract the node mean over non-killer moves
    s = np.add.reduceat(v * qmask, starts); c = np.add.reduceat(qmask.astype(float), starts)
    return (v - (s / np.maximum(c, 1))[nid]) * qmask

def r2(y, cols):
    A = np.c_[[within(c) for c in cols]].T; yy = within(y)
    b, *_ = np.linalg.lstsq(A, yy, rcond=None)
    return 1 - ((yy - A @ b) ** 2).sum() / (yy ** 2).sum(), b

def corr(a, b):
    a, b = within(a), within(b); return (a @ b) / np.sqrt((a @ a) * (b @ b))

def fit(cols, label, show=()):
    M = np.c_[[c for c in cols.values()]].T
    mu_, sd_ = M.mean(0), M.std(0) + 1e-6
    Zs = (M - mu_) / sd_
    r = minimize(lambda w: loss_grad(w, Zs, cut_rel & ~test, 1e-3), np.zeros(M.shape[1]), jac=True,
                 method="L-BFGS-B", options={"maxiter": 800})
    w = r.x / sd_
    held = loss_grad(r.x, Zs, cut_rel & test, 0)[0]
    f = first_cut_index(key(M @ w)); fi = f[cut_rel & test]
    ref = 389 / w[list(cols).index("hs")] if "hs" in cols else 1
    ws = {k: round(float(v * ref)) for k, v in zip(cols, w) if not show or k in show}
    print(f"{label:44s} held-out loss {held:.4f}  first-move {100*np.mean(fi==1):4.1f}%  mean first {fi.mean():5.2f}  beyond2 {100*np.mean(fi>2):4.1f}%   {ws}", flush=True)
    return w

BASE = ["hs", "block", "dn", "fh", "th", "nb_h", "bh", "dome", "extra", "give_climb", "give_win", "dome_block",
        "b_near_ally", "b_near_enemy", "up_steps", "enemy_dist"]
cols = lambda names_, extra={}: {**{n: F(n) for n in names_}, **extra}
without = lambda *drop: [n for n in BASE if n not in drop]

print("== within-node overlap")
for a, b in [("hs", "th"), ("hs", "fh"), ("th", "fh"), ("block", "nb_h"), ("block", "bh"), ("block", "dome"),
             ("block", "b_near_ally"), ("block", "b_near_enemy"), ("block", "give_climb"), ("block", "dome_block"),
             ("nb_h", "bh"), ("enemy_dist", "enemy_dist_before"), ("enemy_dist", "th"), ("enemy_dist", "hs")]:
    print(f"  corr {a:12s} {b:18s} {corr(F(a), F(b)):+.3f}")
for y, xs in [("block", ["nb_h", "bh", "dome", "b_near_ally", "b_near_enemy"]),
              ("block", ["nb_h", "bh", "dome", "b_near_ally", "b_near_enemy", "give_climb", "dome_block", "th"]),
              ("th", ["hs"]), ("hs", ["th", "fh"])]:
    v, b = r2(F(y), [F(x) for x in xs])
    print(f"  {y} explained by {xs}: R2 {v:.3f}")

print("== fits (all depths 2-6)")
fit(cols(BASE), "all 16 (current set)")
print("-- heights (1, 4, 5)")
fit(cols(without("th", "fh")), "no th, fh (climb table only)", ("hs",))
fit(cols(without("hs")), "no hs (th, fh linear only)", ("th", "fh"))
cells = {f"cell{a}{b}": ((F("fh") == a) & (F("th") == b)).astype(float) for a in range(4) for b in range(4)}
cells = {k: v for k, v in cells.items() if v.sum() > 0}
w = fit({**cols(without("hs", "th", "fh")), **cells, "hs": F("hs") * 0 + 1e-9 * np.arange(len(nid)) % 1}, "free 4x4 height table", tuple(cells))
print("-- distance (7)")
fit(cols(without("enemy_dist")), "no enemy_dist", ())
fit(cols(BASE, {"dist_change": F("enemy_dist") - F("enemy_dist_before")}), "enemy_dist + change", ("enemy_dist", "dist_change"))
fit(cols(without("enemy_dist"), {"dist_change": F("enemy_dist") - F("enemy_dist_before")}), "change only", ("dist_change",))
print("-- build (2 vs 8, 9, 10, 16)")
fit(cols(without("block")), "no block", ("nb_h", "bh", "dome", "b_near_ally"))
fit(cols(without("nb_h", "bh", "dome", "b_near_ally")), "no nb_h, bh, dome, b_near_ally", ("block",))
for d in ("nb_h", "bh", "dome", "b_near_ally"):
    fit(cols(without(d)), f"no {d}", ("block",))
print("-- 15")
fit(cols(without("b_near_enemy")), "no b_near_enemy", ())
print("-- god powers (11 and others)")
g = god.astype(int)
ex = F("extra")
split = {"extra_prometheus": ex * (g == 9), "extra_demeter": ex * (g == 4), "extra_hephaestus": ex * (g == 5)}
fit(cols(without("extra"), split), "extra split by god", tuple(split))
pw = {"jump": F("jump"), "swap_push": F("swap_push")}
fit(cols(BASE, pw), "+ jump (Artemis/old Hermes), swap/push (Apollo/Minotaur)", ("jump", "swap_push"))
pw2 = {"jump_artemis": F("jump") * (g == 1), "jump_hermes": F("jump") * (g == 6),
       "swap_apollo": F("swap_push") * (g == 0), "push_minotaur": F("swap_push") * (g == 7)}
fit(cols(without("extra"), {**split, **pw2}), "all powers split by god", tuple(split) + tuple(pw2))
print("== slim proposal")
fit(cols(without("fh", "b_near_enemy")), "drop fh, b_near_enemy", ())
