"""Combined candidates, 5-fold CV on cut-relevant nodes, evaluated where the engine uses the score (depth>=4) and at ply<=1.
Swap/push rows use the enemy's real square (as in extras.py D)."""
import re, time, numpy as np
src = open("extras.py").read()
exec(src.split('print(f"parsed in')[0])          # data + fixcols
from lib import first_cut
t0 = time.time()
def colf(c): return fixcols[c] if c in fixcols else column(c)
BASE = SLIM2_SHARED
TRASH = ["power_1", "power_4", "power_9"]
ADDS = ["b_near_enemy", "own_t_d", "op_up_d2", "op_mob_d"]
models = {"slim2_shared (as played)": (BASE, False, None),
          "+ swap/push fix": (BASE, True, None),
          "+ fix, - power_1/4/9": ([c for c in BASE if c not in TRASH], True, None),
          "+ fix + b_near_enemy": (BASE + ["b_near_enemy"], True, None),
          "+ fix + 4 adds": (BASE + ADDS, True, None),
          "+ fix + 4 adds [train d>=4]": (BASE + ADDS, True, N["d"] >= 4),
          "+ fix [train d>=4]": (BASE, True, N["d"] >= 4)}
FO = folds()
for name, (cols, fixed, trmask) in models.items():
    M = np.column_stack([colf(c) if fixed else column(c) for c in cols])
    loss = np.full(nn, np.nan); fct = np.full(nn, -1); fcn = np.full(nn, -1)
    for f in FO:
        trm = cut_rel & ~f & (trmask if trmask is not None else True)
        w = fit(Sub(trm, M)); te = Sub(cut_rel & f, M); s = te.M @ w
        loss[te.nodes] = te.node_loss(s)
        fct[te.nodes] = first_cut(te, s, killer[(cut_rel & f)[nid]]); fcn[te.nodes] = first_cut(te, s)
    out = []
    for lab, gm in [("all", np.ones(nn, bool)), ("d>=4", N["d"] >= 4), ("ply<=1", N["ply"] <= 1)]:
        m = cut_rel & gm
        out.append(f"{lab} {np.nanmean(loss[m]):.4f} first1 {100*np.mean(fct[m]==1):4.1f}% mean {np.mean(fct[m]):5.2f} (no killers on top: {100*np.mean(fcn[m]==1):4.1f}% {np.mean(fcn[m]):5.2f})")
    print(f"{name:30s} | " + " | ".join(out), flush=True)
print(f"done {time.time()-t0:.0f}s")
