import numpy as np, json
exec(open("ally.py").read().split("models = {")[0])
COLS = [c for c in BASE if c not in ("nb_h", "b_near_ally", "power_5")] + ["ally_climb", "ally_level"]
M = np.column_stack([col_(c) for c in COLS])
wc = fit(S2(cutnodes, M)); wl = fit(S2(allnodes, M, TL), l2=1e-4, maxiter=400)
sd = np.array([col_(c)[allnodes[nid] & keep].std() for c in COLS])
big = np.abs(wc * sd) > 0.03
k = np.sum(wc[big] * wl[big] * sd[big] ** 2) / np.sum(wl[big] ** 2 * sd[big] ** 2)
wa = (wc + k * wl) / 2
# held-out check of the average (5 folds)
FO = folds(); fk = {t: np.full(nn, -1) for t in ("cut", "avg")}
for f in FO:
    c1 = fit(S2(cutnodes & ~f, M)); l1 = fit(S2(allnodes & ~f, M, TL), l2=1e-4, maxiter=400)
    a1 = (c1 + k * l1) / 2
    te = S2(cutnodes & f, M); rows = (cutnodes & f)[nid] & keep
    fk["cut"][te.nodes] = first_cut(te, te.M @ c1, killer[rows]); fk["avg"][te.nodes] = first_cut(te, te.M @ a1, killer[rows])
print(f"{len(COLS)} terms, Lord scale {k:.2f}; held-out first cutter (killers on top): cut fit {fk['cut'][cutnodes].mean():.2f}, average {fk['avg'][cutnodes].mean():.2f}")
scale = 1000 / abs(wa[COLS.index("dome_block")])
NAME = {"op_mob_d": "op_mob", "own_t_d": "own_t"}
opts = {"liberty_order": 1, "liberty_merge": 1, "liberty_order_depth": 4, "liberty_fix_swap": 1, "liberty_w_hs": 0}
for c, w in zip(COLS, wa):
    v = int(round(w * scale))
    if c == "dc": opts.update({f"liberty_w_dc_{g}": v for g in range(12)})
    else: opts[f"liberty_w_{NAME.get(c, c)}"] = v
for c, a, b, w in zip(COLS, wc, k * wl, wa): print(f"  {c:14s} cut {a:+.3f} Lord {b:+.3f} avg {w:+.3f} -> {int(round(w*scale))}")
json.dump(opts, open("final25_opts.json", "w"), indent=1)
