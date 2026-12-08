"""Fit a linear move-ordering score on oracle labels; evaluate on held-out roots."""
import sys
import numpy as np
from scipy.optimize import minimize
from scipy.stats import spearmanr

D = np.load(sys.argv[1])
X, node, cut, val, order, root, god, depth, ttcut = (D[k] for k in
    ["X", "node", "cut", "val", "order", "root", "god", "depth", "ttcut"])
names = list(D["names"])
starts = np.flatnonzero(np.r_[True, node[1:] != node[:-1]])
ends = np.r_[starts[1:], len(node)]
nn = len(starts)
nid = np.repeat(np.arange(nn), ends - starts)
ncut = np.add.reduceat(cut.astype(np.int64), starts)
nroot = root[starts]; ntt = ttcut[starts]; nd = depth[starts]; ngod = god[starts]
test = nroot % 5 == 0
# ordering matters for the cut when the TT move is absent or fails and some other move cuts
cut_rel = (ntt != 1) & (ncut > 0)
all_node = (ncut == 0) & (ntt != 1)
mu = X.mean(0); sd = X.std(0) + 1e-6
Z = (X - mu) / sd

def seg_logsumexp(s, mask_rows=None):
    m = np.maximum.reduceat(s, starts)
    e = np.exp(s - m[nid])
    if mask_rows is not None:
        e = e * mask_rows
    return np.log(np.add.reduceat(e, starts) + 1e-300) + m

def loss_grad(w, Zs, rows_node_mask, l2=1e-3):
    s = Zs @ w
    lse_all = seg_logsumexp(s)
    lse_cut = seg_logsumexp(s, cut)
    sel = rows_node_mask
    L = -(lse_cut - lse_all)[sel].sum() / sel.sum() + l2 * w @ w
    p_all = np.exp(s - lse_all[nid])
    p_cut = np.where(cut == 1, np.exp(s - lse_cut[nid]), 0.0)
    wr = sel[nid].astype(float)
    g = ((p_all - p_cut) * wr) @ Zs / sel.sum() + 2 * l2 * w
    return L, g

def first_cut_index(score):
    """1-based index of the first cutter per node when moves are sorted by score (desc), ties by order."""
    key = np.lexsort((order, -score, nid))
    c = cut[key]; n = nid[key]
    pos = np.arange(len(key)) - starts[n]
    first = np.full(nn, -1)
    idx = np.flatnonzero(c == 1)
    # first occurrence per node
    _, u = np.unique(n[idx], return_index=True)
    first[n[idx][u]] = pos[idx][u] + 1
    return first

def report(name, score):
    f = first_cut_index(score)
    sel = cut_rel & test
    fi = f[sel]
    out = (f"{name:22s} cut-nodes n={sel.sum()}: first move cuts {100*np.mean(fi==1):5.1f}%  "
           f"mean first-cutter {fi.mean():5.2f}  median {np.median(fi):.0f}  cutter beyond LMR-protected(>2) {100*np.mean(fi>2):5.1f}%")
    # all-nodes: rank agreement with the 1-ply value
    sel2 = all_node & test
    rhos = []
    for i in np.flatnonzero(sel2)[:3000]:
        a, b = starts[i], ends[i]
        if b - a > 3:
            r = spearmanr(score[a:b], val[a:b]).correlation
            if np.isfinite(r): rhos.append(r)
    out += f" | all-nodes n={sel2.sum()} spearman(order,val) {np.mean(rhos):.3f}"
    print(out, flush=True)
    return f

base = -order.astype(float)
report("baseline (Fiesta order)", base)
report("base score only", X[:, names.index("base")] * 800 + X[:, names.index("killer")] * 1e6 - order * 1e-6)

train_mask = cut_rel & ~test
w0 = np.zeros(Z.shape[1])
res = minimize(loss_grad, w0, args=(Z, train_mask), jac=True, method="L-BFGS-B", options={"maxiter": 500})
w = res.x
print("fit:", res.message, "loss", round(res.fun, 4))
s_fit = Z @ w
report("linear fit (all feats)", s_fit)
for n_, wi in sorted(zip(names, w / sd), key=lambda t: -abs(t[1] * sd[names.index(t[0])])):
    print(f"   {n_:18s} {wi:+9.4f} per unit   (std-weight {wi*sd[names.index(n_)]:+.3f})")

# per-god breakdown of first-move-cut rate
f_b = first_cut_index(base); f_f = first_cut_index(s_fit)
GN = ["OldApollo", "Artemis", "Athena", "Atlas", "Demeter", "Hephaestus", "OldHermes", "Minotaur", "Pan", "Prometheus", "Apollo", "Hermes"]
print("per god (test cut nodes): first-move cut % base -> fit, mean first-cutter base -> fit")
for g in range(12):
    sel = cut_rel & test & (ngod == g)
    if sel.sum() < 20: continue
    print(f"   {GN[g]:11s} n={sel.sum():4d}  {100*np.mean(f_b[sel]==1):5.1f} -> {100*np.mean(f_f[sel]==1):5.1f}   "
          f"{f_b[sel].mean():5.2f} -> {f_f[sel].mean():5.2f}")
np.savez("results/fit_w.npz", w=w, mu=mu, sd=sd, names=np.array(names))
