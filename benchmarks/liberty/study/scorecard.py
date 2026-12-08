"""Per-feature scorecard on cut labels: 5-fold CV over roots, base = slim2_shared (current reference).
Leave-one-out for members, add-one for candidates; per-node held-out loss / first-cutter saved for breakdowns.
Extra fits: base trained only on depth>=4 nodes, only on depth<=3 nodes (evaluated everywhere)."""
import sys, time, numpy as np
from lib import *

BASE = SLIM2_SHARED
LOO = {c: [c] for c in COMMON} | {"dc": ["dc"], "ht(all)": HT, "power(all)": PW} | {p: [p] for p in PW}
ADD = ["hs", "fh", "th", "bh", "dome", "extra", "b_near_enemy", "enemy_dist", "enemy_dist_before",
       "occ12", "vac12", "occ01", "vac01", "body12", "own_t_d", "own_t", "opp_t_d", "opp_t", "opp_threat_before",
       "my_mob_d", "op_mob_d", "op_mob", "op_up_d2", "op_lvl_d2", "wall_threat2", "jump", "swap_push", "climber"]
models = {"base": BASE}
models |= {f"-{k}": [c for c in BASE if c not in v] for k, v in LOO.items()}
models |= {f"+{c}": BASE + [c] for c in ADD}
models["ht->hs"] = [c for c in BASE if c not in HT] + ["hs"]
models["fiesta3"] = ["hs", "block", "dn"]          # Fiesta's own three terms, refitted
models["mlist16"] = MLIST16
models["mlist16+dc"] = MLIST16 + ["dc"]
allcols = sorted({c for v in models.values() for c in v})
M = design(allcols); ci = {c: i for i, c in enumerate(allcols)}
FO = folds()
res = {}
W = {}
t0 = time.time()
sel_all = cut_rel
for name, cols in models.items():
    idx = [ci[c] for c in cols]
    loss = np.full(nn, np.nan); fc = np.full(nn, -1)
    ws = []
    for f in FO:
        tr = Sub(sel_all & ~f, M[:, idx]); te = Sub(sel_all & f, M[:, idx])
        w = fit(tr); ws.append(w)
        s = te.M @ w
        loss[te.nodes] = te.node_loss(s)
        fc[te.nodes] = first_cut(te, s, killer[(sel_all & f)[nid]])
    res[name] = (loss, fc); W[name] = (cols, np.array(ws))
    L = np.nanmean(loss[sel_all]); F1 = np.mean(fc[sel_all] == 1); MF = np.mean(fc[sel_all])
    print(f"{name:24s} loss {L:.4f}  first1 {100*F1:5.1f}%  mean-first {MF:5.2f}   ({time.time()-t0:5.0f}s)", flush=True)
# depth-specialised base fits, evaluated by CV on all cut-relevant nodes
for tag, m in [("base[train d>=4]", N["d"] >= 4), ("base[train d<=3]", N["d"] <= 3)]:
    idx = [ci[c] for c in BASE]
    loss = np.full(nn, np.nan); fc = np.full(nn, -1); ws = []
    for f in FO:
        tr = Sub(sel_all & ~f & m, M[:, idx]); te = Sub(sel_all & f, M[:, idx])
        w = fit(tr); ws.append(w); s = te.M @ w
        loss[te.nodes] = te.node_loss(s); fc[te.nodes] = first_cut(te, s, killer[(sel_all & f)[nid]])
    res[tag] = (loss, fc); W[tag] = (BASE, np.array(ws))
    print(f"{tag:24s} loss {np.nanmean(loss[sel_all]):.4f}  first1 {100*np.mean(fc[sel_all]==1):5.1f}%", flush=True)
np.savez("scorecard.npz", names=np.array(list(res)), loss=np.array([res[k][0] for k in res]),
         fc=np.array([res[k][1] for k in res]), **{f"W::{k}": v[1] for k, v in W.items()},
         **{f"C::{k}": np.array(v[0]) for k, v in W.items()})
print("saved", round(time.time() - t0), "s")
