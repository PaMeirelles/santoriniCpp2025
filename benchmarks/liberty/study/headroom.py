"""Headroom: how much better Knight orders than the linear score on Paladini's own cut labels (held-out roots, cut-relevant
nodes), and whether a linear score fitted to Knight's policy, or a blend, closes the gap."""
import time, numpy as np
src = open("extras.py").read()
exec(src.split('print(f"parsed in')[0])
from lib import first_cut
K = np.load("knight_rows.npz"); lp = K["lp"].astype(np.float64); va = K["va"].astype(np.float64)
m_ = np.maximum.reduceat(lp, starts); e_ = np.exp(lp - m_[nid]); pk = e_ / np.add.reduceat(e_, starts)[nid]
test = (N["root"] % 5) == 0
def colf(c): return fixcols[c] if c in fixcols else column(c)
COLS = SLIM2_SHARED + ["b_near_enemy", "own_t_d", "op_up_d2", "op_mob_d"]
M = np.column_stack([colf(c) for c in COLS])
w_cut = fit(Sub(cut_rel & ~test, M))
w_kn = fit(Sub(cut_rel & ~test, M, target=pk), l2=1e-4, maxiter=400)
Mb = np.column_stack([M, lp]); w_bl = fit(Sub(cut_rel & ~test, Mb))
print(f"blend: weight on Knight log-prior {w_bl[-1]:.3f} (nats per nat)")
te = Sub(cut_rel & test, M); teb = Sub(cut_rel & test, Mb)
rows = (cut_rel & test)[nid]
kil = killer[rows]
cands = {"linear, fitted to cut labels": te.M @ w_cut, "linear, fitted to Knight policy": te.M @ w_kn,
         "Knight policy itself": lp[rows], "Knight value after move": va[rows], "blend: linear + Knight prior": teb.M @ w_bl}
d = N["d"][te.nodes]; ply = N["ply"][te.nodes]
for name, s in cands.items():
    out = []
    for lab, gm in [("d>=4", d >= 4), ("d<=3", d <= 3), ("ply<=1", ply <= 1)]:
        f0 = first_cut(te, s); f1 = first_cut(te, s, kil)
        out.append(f"{lab}: first1 {100*np.mean(f0[gm]==1):4.1f}% mean {np.mean(f0[gm]):5.2f} | killers on top {100*np.mean(f1[gm]==1):4.1f}% {np.mean(f1[gm]):5.2f}")
    print(f"{name:32s} " + "  ||  ".join(out), flush=True)
