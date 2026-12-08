"""Knight's move-phase prior only (one network call per node: which worker goes where), builds ordered by the linear score."""
import numpy as np
exec(open("headroom.py").read().split("cands = {")[0])
lm = K["lm"].astype(np.float64)
Mm = np.column_stack([M, lm]); w_bm = fit(Sub(cut_rel & ~test, Mm)); tem = Sub(cut_rel & test, Mm)
lin = te.M @ w_cut; d = N["d"][te.nodes]; ply = N["ply"][te.nodes]
cands = {"move prior, builds by linear": lm[rows] * 1000 + lin, "blend: linear + move prior": tem.M @ w_bm}
print(f"blend weight on move prior {w_bm[-1]:.3f}")
for name, s in cands.items():
    out = []
    for lab, gm in [("d>=4", d >= 4), ("d<=3", d <= 3), ("ply<=1", ply <= 1)]:
        f0 = first_cut(te, s); f1 = first_cut(te, s, kil)
        out.append(f"{lab}: first1 {100*np.mean(f0[gm]==1):4.1f}% mean {np.mean(f0[gm]):5.2f} | killers on top {100*np.mean(f1[gm]==1):4.1f}% {np.mean(f1[gm]):5.2f}")
    print(f"{name:32s} " + "  ||  ".join(out), flush=True)
