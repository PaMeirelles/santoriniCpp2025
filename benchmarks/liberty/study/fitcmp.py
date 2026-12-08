"""Refit on the fixed features (feats4), depth >= 4 nodes, winning moves removed. Two targets on the same terms:
 cut: listwise log loss on Paladini's cut labels (cut-relevant nodes);
 lord: cross-entropy to softmax(beta * Lord value after the move), beta calibrated once on the cut labels
       (so both weight sets are in the same nats-per-unit scale). Knight's value done the same way for context.
Weights averaged over 5 folds of roots; held-out metrics on the other fold."""
import os, json, time, numpy as np
os.environ.setdefault("PREP", "prep4.npz")
from lib import *
t0 = time.time()
LINES = open("C:/santorini/worktrees/liberty/benchmarks/liberty/results/nodes_games_d8.jsonl").read().splitlines()
win = np.zeros(len(node), bool)
for i in range(nn):
    ms = json.loads(LINES[N["line"][i]])["m"]
    for j in range(starts[i], ends[i]): win[j] = bool(ms[order[j]][9])
keep = ~win
nkeep = np.add.reduceat(keep.astype(int), starts)
ncut_nw = np.add.reduceat((cut * keep).astype(int), starts)
deep = N["d"] >= 4
cutnodes = deep & (N["ttcut"] != 1) & (ncut_nw > 0) & (nkeep > 1)
allnodes = deep & (nkeep > 1)
lord = np.load("lord_rows.npz"); kn = np.load("knight_rows.npz")
vL = lord["va"].astype(float); vK = kn["va"].astype(float); lpL = lord["lp"].astype(float)

class S2(Sub):
    def __init__(self, node_mask, M, target=None):
        rows = node_mask[nid] & keep
        self.M = M[rows]; self.cut = cut[rows].astype(np.float64); self.nid_global = nid[rows]
        u, inv = np.unique(self.nid_global, return_inverse=True)
        self.nodes = u; self.inv = inv; self.n = len(u)
        self.starts = np.flatnonzero(np.r_[True, inv[1:] != inv[:-1]])
        self.target = None if target is None else target[rows]

def soft(v, beta, mask):
    s = beta * v; s = np.where(mask[nid] & keep, s, -1e9)
    m = np.maximum.reduceat(s, starts); e = np.exp(s - m[nid]) * keep
    return e / np.add.reduceat(e, starts)[nid]

def calib(v):   # beta maximising the cut-label likelihood of beta * v on deep cut-relevant nodes
    sub = S2(cutnodes, v[:, None])
    best = min(np.linspace(0.5, 30, 60), key=lambda b: sub.node_loss(b * sub.M[:, 0]).mean())
    return best
bL, bK = calib(vL), calib(vK)
print(f"beta: Lord {bL:.1f}, Knight {bK:.1f} (score = beta x value)")
TL, TK = soft(vL, bL, allnodes), soft(vK, bK, allnodes)

TRASH = ["power_1", "power_4", "power_9"]
COLS = [c for c in SLIM2_SHARED if c not in TRASH] + ["give_level", "give_down", "op_mob_d", "own_t_d"]
M = design(COLS)
FO = folds()
W = {k: [] for k in ["cut", "lord", "knight"]}
held = {k: np.full(nn, np.nan) for k in ["cut", "lord", "knight", "lord_value", "lord_policy"]}
fc = {k: np.full(nn, -1) for k in held}; fck = {k: np.full(nn, -1) for k in held}
for f in FO:
    wc = fit(S2(cutnodes & ~f, M)); wl = fit(S2(allnodes & ~f, M, TL), l2=1e-4, maxiter=400)
    wk = fit(S2(allnodes & ~f, M, TK), l2=1e-4, maxiter=400)
    W["cut"].append(wc); W["lord"].append(wl); W["knight"].append(wk)
    te = S2(cutnodes & f, M); rows = (cutnodes & f)[nid] & keep
    for k, s in [("cut", te.M @ wc), ("lord", te.M @ wl), ("knight", te.M @ wk), ("lord_value", bL * vL[rows]), ("lord_policy", lpL[rows])]:
        held[k][te.nodes] = te.node_loss(s); fc[k][te.nodes] = first_cut(te, s); fck[k][te.nodes] = first_cut(te, s, killer[rows])
    print(f"fold done {time.time()-t0:.0f}s", flush=True)
W = {k: np.array(v) for k, v in W.items()}
sd = np.array([column(c)[allnodes[nid] & keep].std() for c in COLS])
np.savez("fitcmp.npz", cols=np.array(COLS), **{f"W_{k}": v for k, v in W.items()}, sd=sd)
print("\nheld-out on deep cut-relevant nodes (wins removed): cut log loss | first move cuts | mean first cutter | same with killers on top")
for k in held:
    m = cutnodes
    print(f"  {k:12s} {np.nanmean(held[k][m]):.4f} | {100*np.mean(fc[k][m]==1):4.1f}% | {np.mean(fc[k][m]):5.2f} | {100*np.mean(fck[k][m]==1):4.1f}% {np.mean(fck[k][m]):5.2f}")
print("\nweights, nats per unit (fold spread in brackets); 'per sd' = weight x feature sd, the size of a typical effect")
print(f"{'term':14s} {'cut':>14s} {'Lord':>14s} {'Knight':>8s} | {'cut/sd':>7s} {'Lord/sd':>7s} | note")
for j, c in enumerate(COLS):
    mc, ml, mk = W["cut"][:, j].mean(), W["lord"][:, j].mean(), W["knight"][:, j].mean()
    ec, el = W["cut"][:, j].std(), W["lord"][:, j].std()
    pc, pl = mc * sd[j], ml * sd[j]
    note = ""
    if np.sign(mc) != np.sign(ml) and max(abs(pc), abs(pl)) > 0.03: note = "SIGN DIFFERS"
    elif min(abs(pc), abs(pl)) > 0.02 and max(abs(pc), abs(pl)) / max(min(abs(pc), abs(pl)), 1e-9) > 2.5: note = "size differs >2.5x"
    print(f"{c:14s} {mc:+7.2f} ({ec:4.2f}) {ml:+7.2f} ({el:4.2f}) {mk:+8.2f} | {pc:+7.3f} {pl:+7.3f} | {note}")
print(f"done {time.time()-t0:.0f}s")
