"""Shared data + listwise fitting for the Liberty feature study (game-position labels, nodes_games_d8)."""
import os, json, numpy as np
from scipy.optimize import minimize
HERE = os.path.dirname(os.path.abspath(__file__))
D = np.load(os.path.join(HERE, os.environ.get("PREP", "prep.npz")))
X = D["X"]; names = [str(n) for n in D["names"]]; node = D["node"]; cut = D["cut"].astype(np.int8)
val = D["val"]; order = D["order"]; kind = D["kind"]; root = D["root"]; god = D["god"].astype(int); depth = D["depth"]
starts = np.flatnonzero(np.r_[True, node[1:] != node[:-1]]); ends = np.r_[starts[1:], len(node)]
nn = len(starts); nid = np.repeat(np.arange(nn), ends - starts)
N = {k[2:]: D[k] for k in D.files if k.startswith("n_")}       # per-node: d a b ply mover opp blocks domes ttcut root
ncut = np.add.reduceat(cut.astype(np.int64), starts)
cut_rel = (N["ttcut"] != 1) & (ncut > 0)          # ordering decides the cut: TT move absent or failing, someone cuts
all_node = (N["ttcut"] != 1) & (ncut == 0)
col = {n: i for i, n in enumerate(names)}
F = lambda f: X[:, col[f]].astype(np.float64)
killer = X[:, col["killer"]] > 0
climber = kind == 1
GN = ["OldApollo", "Artemis", "Athena", "Atlas", "Demeter", "Hephaestus", "OldHermes", "Minotaur", "Pan", "Prometheus", "Apollo", "Hermes"]

# ---- derived columns (engine units, as in liberty_order_score)
fh, th = F("fh").astype(int), F("th").astype(int)
g = god
power = (np.where(np.isin(g, [4, 5, 9]), F("extra"), 0) + np.where(g == 3, F("dome"), 0)
         + np.where(np.isin(g, [0, 7, 10]), F("swap_push"), 0) + np.where(np.isin(g, [1, 6]), F("jump"), 0)
         + np.where(g == 11, F("hermes2"), 0))
DER = {"dc": F("enemy_dist") - F("enemy_dist_before"), "body12": F("occ12") - F("vac12"), "power": power}
for a in range(4):
    for b in range(4):
        if (a, b) != (0, 0):
            DER[f"ht_{a}{b}"] = ((fh == a) & (th == b)).astype(float)
for k in range(12):
    if k != 10 and (power * (g == k)).any():
        DER[f"power_{k}"] = power * (g == k)
HT = [k for k in DER if k.startswith("ht_")]
PW = [k for k in DER if k.startswith("power_")]


def column(name):
    return DER[name] if name in DER else F(name)


def design(cols):
    return np.column_stack([column(c) for c in cols])


COMMON = ["block", "dn", "nb_h", "give_climb", "give_win", "dome_block", "b_near_ally", "up_steps", "wall_climb_h0", "wall_climb_h1"]
SLIM2_SHARED = COMMON + HT + PW + ["dc"]
MLIST16 = ["hs", "block", "dn", "fh", "th", "nb_h", "bh", "dome", "extra", "give_climb", "give_win", "dome_block",
           "b_near_ally", "b_near_enemy", "up_steps", "enemy_dist"]


class Sub:
    """Contiguous rows of a node subset."""
    def __init__(self, node_mask, M, target=None):
        rows = node_mask[nid]
        self.M = M[rows]; self.cut = cut[rows].astype(np.float64)
        self.nid_global = nid[rows]
        u, inv = np.unique(self.nid_global, return_inverse=True)
        self.nodes = u; self.inv = inv; self.n = len(u)
        self.starts = np.flatnonzero(np.r_[True, inv[1:] != inv[:-1]])
        self.target = None if target is None else target[rows]

    def lse(self, s, mask=None):
        m = np.maximum.reduceat(s, self.starts)
        e = np.exp(s - m[self.inv])
        if mask is not None:
            e = e * mask
        return np.log(np.add.reduceat(e, self.starts) + 1e-300) + m

    def node_loss(self, s):
        if self.target is None:      # -log P(first pick is a cutter)
            return -(self.lse(s, self.cut) - self.lse(s))
        lse = self.lse(s)            # cross-entropy against a soft target distribution per node
        return -np.add.reduceat(self.target * (s - lse[self.inv]), self.starts)

    def loss_grad(self, w, Z, l2):
        s = Z @ w
        lse = self.lse(s); p = np.exp(s - lse[self.inv])
        if self.target is None:
            lc = self.lse(s, self.cut)
            q = np.where(self.cut > 0, np.exp(s - lc[self.inv]), 0.0)
            L = -(lc - lse).sum() / self.n
        else:
            q = self.target
            L = -np.add.reduceat(q * (s - lse[self.inv]), self.starts).sum() / self.n
        gr = (p - q) @ Z / self.n
        return L + l2 * w @ w, gr + 2 * l2 * w


def fit(train, l2=1e-3, maxiter=600):
    mu = train.M.mean(0); sd = train.M.std(0) + 1e-6
    Z = (train.M - mu) / sd
    r = minimize(lambda w: train.loss_grad(w, Z, l2), np.zeros(Z.shape[1]), jac=True, method="L-BFGS-B",
                 options={"maxiter": maxiter})
    return r.x / sd       # raw-unit weights (score = M @ w; the constant does not matter within a node)


def first_cut(sub, s, on_top=None):
    """1-based index of the first cutter when moves are sorted by s (desc), killers on top when on_top given."""
    key = s + (0 if on_top is None else on_top * 1e9)
    o = np.lexsort((-key, sub.inv))
    c = sub.cut[o]; inv = sub.inv[o]
    pos = np.arange(len(o)) - sub.starts[inv]
    f = np.full(sub.n, 10 ** 6)
    idx = np.flatnonzero(c > 0)
    np.minimum.at(f, inv[idx], pos[idx] + 1)
    return f


def folds(k=5):
    return [(N["root"] % k) == i for i in range(k)]
