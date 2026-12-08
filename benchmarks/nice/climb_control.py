"""Control for athena_climb_fit.py: the same 'climb squares' feature (empty non-dome neighbours one
level up, to h1/h2) per god, stm / waiting, each fitted alone next to Fiesta q + god offsets.
If every god gets a similar weight, the Athena signal is general next-level support, not her power."""
import sys
from pathlib import Path
import numpy as np
LAB = Path("C:/santorini/worktrees/qsearch-autopsy/lab")
sys.path.insert(0, str(LAB))
from features import load, design, fit_logistic, predict, ll  # noqa: E402
NB = [[r2 * 5 + c2 for r2 in range(max(0, r - 1), min(5, r + 2)) for c2 in range(max(0, c - 1), min(5, c + 2))
       if (r2, c2) != (r, c)] for r in range(5) for c in range(5)]
NAMES = dict(zip("0123456789AB", ["oApollo", "Artemis", "Athena", "Atlas", "Demeter", "Heph", "oHermes",
                                   "Minotaur", "Pan", "Prometheus", "Apollo", "Hermes"]))

def feats(folder):
    rows = [l.split()[0] for l in (folder / "positions.txt").read_text().splitlines() if l.strip()]
    F = {}
    for i, p in enumerate(rows):
        h = [int(p[2 * s]) for s in range(25)]; occ = [p[2 * s + 1] for s in range(25)]
        gray_tm = p[50] == "0"
        for side_gray, god in ((True, p[51]), (False, p[52])):
            me = "G" if side_gray else "B"; stm = side_gray == gray_tm
            n = sum(1 for s in range(25) if occ[s] == me for q in NB[s] if occ[q] == "N" and h[q] == h[s] + 1 and h[q] <= 2)
            key = (god, "stm" if stm else "wait")
            F.setdefault(key, np.zeros(len(rows)))[i] += (1 if stm else -1) * n
    return F

tr, te = load(LAB), load(LAB / "fresh"); ftr, fte = feats(LAB), feats(LAB / "fresh")
gods = sorted(set(tr["stm_god"]) | set(te["stm_god"]))[1:]
Xtr0, Xte0 = design(tr, "fq", False, gods), design(te, "fq", False, gods)
p0 = predict(Xte0, fit_logistic(Xtr0, tr["y"]))
base = ll(p0, te["y"])
print(f"{'god':11s} {'stm pts':>8s} {'wait pts':>8s} {'test dLL x1e-3':>15s}")
for g in "0123456789AB":
    if (g, "stm") not in ftr or (g, "stm") not in fte: continue
    A = np.stack([ftr[(g, "stm")], ftr[(g, "wait")]], 1); B = np.stack([fte[(g, "stm")], fte[(g, "wait")]], 1)
    w = fit_logistic(np.hstack([Xtr0, A]), tr["y"]); p = predict(np.hstack([Xte0, B]), w)
    print(f"{NAMES[g]:11s} {400*w[-2]/w[1]:+8.0f} {400*w[-1]/w[1]:+8.0f} {1000*(ll(p, te['y'])-base):+15.3f}")
