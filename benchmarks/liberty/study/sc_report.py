"""Breakdown of the scorecard: held-out loss change per feature, overall and by depth, ply, mover god,
opponent god and game phase. LOO rows: loss(without) - loss(base) > 0 means the feature helps.
ADD rows: loss(base) - loss(with) > 0 means adding it helps. Units: milli-nats per cut-relevant node.
SE by bootstrap over roots."""
import numpy as np
from lib import *
S = np.load("scorecard.npz")
names = [str(x) for x in S["names"]]; L = S["loss"]; FC = S["fc"]
base = L[names.index("base")]; fbase = FC[names.index("base")]
sel = cut_rel
roots = N["root"]
ur = np.unique(roots[sel]); rid = {r: i for i, r in enumerate(ur)}
rng = np.random.default_rng(1)
B = [rng.integers(0, len(ur), len(ur)) for _ in range(200)]
node_root = np.array([rid.get(r, -1) for r in roots])

def agg(delta, mask):
    m = sel & mask
    v = delta[m]; r = node_root[m]
    if m.sum() < 30: return np.nan, np.nan, m.sum()
    sums = np.bincount(r, v, len(ur)); cnts = np.bincount(r, None, len(ur))
    est = sums.sum() / cnts.sum()
    bs = [sums[b].sum() / max(cnts[b].sum(), 1) for b in B]
    return est, np.std(bs), m.sum()

groups = {"all": np.ones(nn, bool), "d<=3": N["d"] <= 3, "d>=4": N["d"] >= 4, "ply0-1": N["ply"] <= 1,
          "early(<=10 blocks)": N["blocks"] <= 10, "late(>=20 blocks)": N["blocks"] >= 20}
for gname in ["Artemis", "Athena", "Atlas", "Demeter", "Hephaestus", "Minotaur", "Pan", "Prometheus", "Apollo", "Hermes"]:
    groups[f"mover {gname}"] = N["mover"] == GN.index(gname)
for gname in ["Pan", "Hermes", "Apollo", "Minotaur"]:
    groups[f"vs {gname}"] = N["opp"] == GN.index(gname)

rows = []
for i, nm in enumerate(names):
    if nm == "base": continue
    if nm.startswith("-") or nm == "ht->hs":
        delta = L[i] - base           # > 0: removing it hurts -> feature helps
    elif nm.startswith("+"):
        delta = base - L[i]           # > 0: adding it helps
    else:
        delta = base - L[i]           # alternative full models: > 0 means better than base
    rows.append((nm, {g: agg(delta, m) for g, m in groups.items()},
                 np.mean(FC[i][sel] == 1) - np.mean(fbase[sel] == 1), np.mean(FC[i][sel]) - np.mean(fbase[sel])))
order = sorted(rows, key=lambda r: -r[1]["all"][0])
print("feature/model             all(mnat)  se   | d<=3    d>=4   ply<=1  early   late  | first1 change, mean-first change")
for nm, g, df1, dmf in order:
    a = g["all"]
    print(f"{nm:24s} {1000*a[0]:+7.1f} {1000*a[1]:5.1f} | " + " ".join(f"{1000*g[k][0]:+6.1f}" for k in ["d<=3", "d>=4", "ply0-1", "early(<=10 blocks)", "late(>=20 blocks)"])
          + f" | {100*df1:+5.1f}%  {dmf:+5.2f}")
print("\nper mover god (mnat; se in brackets), LOO/ADD of the main features")
keep = [r for r in order if r[0] in ("-dc", "-ht(all)", "-power(all)", "-dome_block", "-give_climb", "-give_win", "-up_steps", "-dn",
                                     "-block", "-nb_h", "-b_near_ally", "-wall_climb_h0", "-wall_climb_h1", "+op_up_d2", "+op_lvl_d2",
                                     "+enemy_dist", "+occ12", "+vac12", "+vac01", "+own_t_d", "+opp_t_d", "+op_mob_d", "+climber", "fiesta3", "mlist16")]
gods = [k for k in groups if k.startswith("mover") or k.startswith("vs")]
print(f"{'':22s}" + "".join(f"{k.replace('mover ', ''):>11s}" for k in gods))
for nm, g, *_ in keep:
    print(f"{nm:22s}" + "".join(f"{1000*g[k][0]:+7.1f}({1000*g[k][1]:3.0f})" if np.isfinite(g[k][0]) else f"{'n/a':>11s}" for k in gods))
print("\nnode counts:", {k: int((sel & m).sum()) for k, m in groups.items()})
