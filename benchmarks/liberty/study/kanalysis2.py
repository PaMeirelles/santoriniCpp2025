"""Knight vs Paladini's cut labels, per feature.
A. slim2_shared features (the set in games) fitted listwise to: Paladini cut labels (all depths / depth>=4) and
   Knight's full-move policy (sample of all nodes / depth>=4 / root nodes). Same units: nats per feature unit.
   Also within-node OLS of Knight's value after the move (value points x1000 per unit).
B. Candidates added one at a time to slim2_shared: their weight and the held-out gain under each target
   (Knight: cross-entropy gain on held-out roots; cut: from the scorecard)."""
import numpy as np
from lib import *
K = np.load("knight_rows.npz"); lp = K["lp"].astype(np.float64); va = K["va"].astype(np.float64)
m = np.maximum.reduceat(lp, starts); e = np.exp(lp - m[nid]); pk = e / np.add.reduceat(e, starts)[nid]
rng = np.random.default_rng(5); samp = np.zeros(nn, bool); samp[rng.choice(nn, 9000, replace=False)] = True
test = (N["root"] % 5) == 0

def kfit(cols, mask, l2=1e-4):
    M = design(cols).astype(np.float32)
    w = fit(Sub(mask & ~test, M, target=pk), l2=l2, maxiter=400)
    te = Sub(mask & test, M, target=pk)
    return w, te.node_loss(te.M @ w).mean()

def cfit(cols, mask):
    M = design(cols).astype(np.float32)
    w = fit(Sub(mask & ~test, M), l2=1e-3)
    te = Sub(mask & test, M)
    return w, te.node_loss(te.M @ w).mean()

def vols(cols, mask):
    rows = mask[nid]
    def dm(v):
        mu = np.add.reduceat(v * rows, starts) / np.maximum(np.add.reduceat(rows.astype(float), starts), 1)
        return (v - mu[nid])[rows]
    A = np.column_stack([dm(column(c)) for c in cols]); y = dm(va)
    b, *_ = np.linalg.lstsq(A, y, rcond=None)
    return b, A.std(0)

BASE = SLIM2_SHARED
wc, lc = cfit(BASE, cut_rel); wc4, lc4 = cfit(BASE, cut_rel & (N["d"] >= 4))
wk, lk = kfit(BASE, samp); wk4, _ = kfit(BASE, samp & (N["d"] >= 4)); wkr, _ = kfit(BASE, N["ply"] == 0)
wkc, _ = kfit(BASE, cut_rel)
bv, sd = vols(BASE, samp)
print(f"A. slim2_shared weights (nats per unit). cut held-out loss {lc:.4f}, Knight held-out CE {lk:.4f}")
print(f"{'feature':14s} {'cut':>7s} {'cut d4+':>7s} | {'Knight':>7s} {'K d4+':>7s} {'K root':>7s} {'K@cut':>7s} | {'Kvalue':>7s} | sd    agree?")
for j, c in enumerate(BASE):
    agree = "yes" if np.sign(wc[j]) == np.sign(wk[j]) else "NO"
    if abs(wk[j]) * sd[j] < 0.02 or abs(wc[j]) * sd[j] < 0.02: agree += " (small)"
    print(f"{c:14s} {wc[j]:+7.3f} {wc4[j]:+7.3f} | {wk[j]:+7.3f} {wk4[j]:+7.3f} {wkr[j]:+7.3f} {wkc[j]:+7.3f} | {1000*bv[j]:+7.1f} | {sd[j]:.3f} {agree}")

print("\nB. candidates added to slim2_shared, one at a time")
print(f"{'candidate':18s} {'cut w':>7s} {'cut gain':>9s} | {'Knight w':>8s} {'K gain':>8s} | {'Kvalue w':>8s}  (gains: held-out mnat, > 0 = helps)")
CAND = ["hs", "fh", "th", "bh", "dome", "extra", "b_near_enemy", "enemy_dist", "occ12", "vac12", "occ01", "vac01",
        "body12", "op_up_d2", "op_lvl_d2", "op_mob_d", "my_mob_d", "own_t_d", "opp_t_d", "wall_threat2", "climber"]
for c in CAND:
    w1, l1 = cfit(BASE + [c], cut_rel); w2, l2_ = kfit(BASE + [c], samp); b3, _ = vols(BASE + [c], samp)
    print(f"{c:18s} {w1[-1]:+7.3f} {1000*(lc-l1):+9.1f} | {w2[-1]:+8.3f} {1000*(lk-l2_):+8.1f} | {1000*b3[-1]:+8.1f}", flush=True)

print("\nC. LOO under the Knight target (held-out CE gain of each slim2 member, mnat)")
for grp, cols in {**{c: [c] for c in COMMON}, "dc": ["dc"], "ht(all)": HT, "power(all)": PW, **{p: [p] for p in PW}}.items():
    _, l_ = kfit([c for c in BASE if c not in cols], samp)
    print(f"  -{grp:14s} Knight CE {1000*(l_-lk):+7.1f}", flush=True)
