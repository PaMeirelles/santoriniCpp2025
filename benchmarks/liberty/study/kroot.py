"""Root vs interior: how each played ordering ranks the moves Knight likes, among the non-TT moves of a node.
Knight mass captured in the first 1 / 2 (LMR-protected) / 5 slots, and the rank of Knight's favourite.
Also: the share of nodes whose first cutter (Paladini label) is Knight's favourite."""
import numpy as np
from variants import *
K = np.load("knight_rows.npz"); lp = K["lp"].astype(np.float64); va = K["va"].astype(np.float64)
m = np.maximum.reduceat(lp, starts); e = np.exp(lp - m[nid]); pk = e / np.add.reduceat(e, starts)[nid]
def ranks(key):
    o = np.lexsort((-key, nid))
    r = np.empty(len(o), np.int64); r[o] = np.arange(len(o)) - starts[nid[o]]
    return r      # 0-based slot within node
kfav = ranks(lp)          # Knight's own order
vfav = ranks(va)
groups = {"root (ply 0)": N["ply"] == 0, "ply 1": N["ply"] == 1, "ply 2": N["ply"] == 2, "ply 3+": N["ply"] >= 3,
          "depth>=4": N["d"] >= 4, "depth<=3": N["d"] <= 3,
          "cut-relevant": cut_rel, "all-node (nobody cuts)": all_node, "TT move cut": N["ttcut"] == 1}
VAR = ["fiesta", "mw_d4", "mlist_d4", "merged_d4", "slim2_none", "slim2_shared", "body12_vac01"]
R = {v: ranks(keys[v]) for v in VAR}
R["knight-value"] = vfav
print("Knight policy mass in the ordering's first 2 non-TT slots (LMR-protected) | first slot | first 5 | mean slot of Knight's favourite")
for gname, gm in groups.items():
    rows = gm[nid]
    print(f"\n== {gname}: {gm.sum()} nodes")
    for v in VAR + ["knight-value"]:
        r = R[v]
        m2 = np.add.reduceat(pk * (r < 2) * rows, starts)[gm].mean()
        m1 = np.add.reduceat(pk * (r < 1) * rows, starts)[gm].mean()
        m5 = np.add.reduceat(pk * (r < 5) * rows, starts)[gm].mean()
        fav = (kfav == 0) & rows
        slot = np.zeros(nn); np.add.at(slot, nid[fav], r[fav])
        print(f"  {v:13s} top2 {100*m2:5.1f}%  top1 {100*m1:5.1f}%  top5 {100*m5:5.1f}%  Knight-favourite slot {slot[gm].mean()+1:5.2f}")
# agreement of Knight's favourite with Paladini's cut label, by group
print("\nP(Knight's favourite non-TT move is a cutter) vs P(random move cuts), cut-relevant nodes")
for gname, gm in groups.items():
    g2 = gm & cut_rel
    if g2.sum() < 30: continue
    fav = (kfav == 0)
    kc = np.zeros(nn); np.add.at(kc, nid[fav], cut[fav])
    rc = np.add.reduceat(cut.astype(float), starts) / (ends - starts)
    print(f"  {gname:24s} n={g2.sum():5d}  Knight favourite cuts {100*kc[g2].mean():5.1f}%   random move cuts {100*rc[g2].mean():5.1f}%")
