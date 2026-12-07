import sys, numpy as np
sys.argv = [sys.argv[0], "results/nodes_d8_feats.npz"]
src = open("fit_order.py").read().split('base = -order.astype(float)')[0]
exec(src)
from scipy.optimize import minimize
base = -order.astype(float)

def fit(cols, mask, extra_allnode=0.0, l2=1e-3):
    Zs = Z[:, cols]
    def lg(w):
        L, g = loss_grad(w, Zs, mask, l2)
        if extra_allnode:
            s = Zs @ w
            # listwise on all-nodes: target softmax(val/100)
            v = np.clip(val, -3000, 3000) / 100.0
            lse_s = seg_logsumexp(s); lse_v = seg_logsumexp(v)
            pv = np.exp(v - lse_v[nid]); ps = np.exp(s - lse_s[nid])
            sel = (all_node & ~test)
            wr = sel[nid].astype(float)
            L2 = -(pv * (s - lse_s[nid]) * wr).sum() / sel.sum()
            g2 = ((ps - pv) * wr) @ Zs / sel.sum()
            L += extra_allnode * L2; g = g + extra_allnode * g2
        return L, g
    r = minimize(lg, np.zeros(len(cols)), jac=True, method="L-BFGS-B", options={"maxiter": 500})
    return r.x, Zs @ r.x

allc = list(range(len(names)))
print("== reference"); report("baseline", base)
w, s = fit(allc, cut_rel & ~test); report("linear all", s)
w, s = fit(allc, cut_rel & ~test, extra_allnode=1.0); report("linear all + allnode rank", s)
cheap = [names.index(n) for n in ["base", "killer", "climber", "hs", "block", "th", "nb_h", "bh", "dome", "extra",
                                  "give_climb", "b_near_ally", "b_near_enemy", "up_steps", "enemy_dist", "dn"]]
w, s = fit(cheap, cut_rel & ~test); report("cheap (no threat/mob)", s)
cheap2 = cheap + [names.index("opp_t_d"), names.index("give_win")]
w, s = fit(cheap2, cut_rel & ~test); report("cheap + opp threats", s)
# per-god linear (own god of side to move), all features
s_pg = np.zeros(len(order))
for g in range(12):
    rows_g = (ngod == g)
    if rows_g.sum() < 50: continue
    wg, _ = fit(allc, cut_rel & ~test & rows_g, l2=3e-3)
    r = rows_g[nid]
    s_pg[r] = Z[r] @ wg
report("per-god linear", s_pg)
# nonlinear upper bound: GBM classifier on cut within relevant training nodes
from sklearn.ensemble import HistGradientBoostingClassifier
tr = (cut_rel & ~test)[nid]
Xg = np.c_[X, ngod[nid]]
clf = HistGradientBoostingClassifier(max_iter=300, learning_rate=0.1, max_leaf_nodes=63, categorical_features=[Xg.shape[1]-1])
clf.fit(Xg[tr], cut[tr])
s_gbm = clf.predict_proba(Xg)[:, 1]
report("GBM upper bound", np.log(s_gbm + 1e-9))
