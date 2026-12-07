import sys, json, numpy as np
sys.argv = [sys.argv[0], "results/nodes_d8_feats.npz"]
exec(open("fit_order.py").read().split('base = -order.astype(float)')[0])
_fm = open("fit_more.py").read()
from scipy.optimize import minimize
exec(_fm[_fm.index("def fit("):_fm.index("allc = list")])
# join eval-after
ev_nodes = []; cur = {}
for line in open("results/nodes_evalafter.txt"):
    if line[0] == "#": ev_nodes.append(cur); cur = {}; continue
    *k, e = map(int, line.split()); cur[tuple(k)] = e
E = np.zeros(len(order)); miss = 0; ri = 0
for ni, line in enumerate(open("results/nodes_d8.jsonl")):
    r = json.loads(line); d = ev_nodes[ni]
    for m in r["m"]:
        if m[0] == 0: continue
        k = (m[2], m[3], m[4], m[5], m[6], m[7], m[8])
        if m[9]: E[ri] = 10000
        elif k in d: E[ri] = d[k]
        else: miss += 1
        ri += 1
print("missing", miss)
np.save("results/nodes_evalafter.npy", E)
base = -order.astype(float)
report("baseline", base)
killer = X[:, names.index("killer")]
report("eval-after only (+killer)", np.clip(E, -3000, 3000) + killer * 1e5)
Ez = ((np.clip(E, -3000, 3000) - np.clip(E, -3000, 3000).mean()) / np.clip(E, -3000, 3000).std())[:, None]
global Z
Zfull = Z
Z = np.c_[Zfull, Ez]
cheap = [names.index(n) for n in ["base", "killer", "climber", "hs", "block", "th", "nb_h", "bh", "dome", "extra",
                                  "give_climb", "b_near_ally", "b_near_enemy", "up_steps", "enemy_dist", "dn"]]
ecol = Z.shape[1] - 1
w, s = fit([names.index("base"), names.index("killer"), ecol], cut_rel & ~test); report("fit base+killer+eval", s); print("   w", np.round(w, 3))
w, s = fit(cheap, cut_rel & ~test); report("fit cheap", s)
w, s = fit(cheap + [ecol], cut_rel & ~test); report("fit cheap+eval", s)
w, s = fit(list(range(Z.shape[1])), cut_rel & ~test); report("fit all+eval", s)
