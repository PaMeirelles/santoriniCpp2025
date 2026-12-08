"""Nice probe: q-search value (evalq) of nice.exe per setting, calibrated (scale + god offsets) on the
Fury self-play set and scored on the fresh Dec 6 set, as viper_probe.py, plus the Athena-game subset
and a game-clustered SE of the change vs Fiesta (athena_climb 0).
Usage: python nice_probe.py <nice.exe> stm/wait ..."""
import subprocess, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import numpy as np
LAB = Path("C:/santorini/worktrees/qsearch-autopsy/lab")
sys.path.insert(0, str(LAB))
from features import load, design, fit_logistic, predict  # noqa: E402
EXE = sys.argv[1]
tr, te = load(LAB), load(LAB / "fresh")
gods = sorted(set(tr["stm_god"]) | set(te["stm_god"]))[1:]
ath = (te["stm_god"] == "2") | (te["opp_god"] == "2")

def q(folder, s, w):
    pos = [l.split()[0] for l in (folder / "positions.txt").read_text().splitlines() if l.strip()]
    inp = f"setoption name athena_climb_stm value {s}\nsetoption name athena_climb_wait value {w}\n"
    inp += "".join(f"position {p}\nevalq\n" for p in pos) + "quit\n"
    out = subprocess.run([EXE], input=inp, capture_output=True, text=True).stdout
    return np.array([float(l.split()[4]) for l in out.splitlines() if l.startswith("info static")])

def losses(sw):
    s, w = sw
    X = design(dict(tr, fq=q(LAB, s, w)), "fq", False, gods)
    wt = fit_logistic(X, tr["y"])
    p = np.clip(predict(design(dict(te, fq=q(LAB / "fresh", s, w)), "fq", False, gods), wt), 1e-6, 1 - 1e-6)
    return -(te["y"] * np.log(p) + (1 - te["y"]) * np.log(1 - p))

grid = [(0, 0)] + [tuple(float(x) for x in a.split("/")) for a in sys.argv[2:]]
with ThreadPoolExecutor(6) as pool:
    L = list(pool.map(losses, grid))
base = L[0]
print(f"test {len(base)} positions, Athena games {ath.sum()} ({ath.mean():.1%}), {len(set(te['game'][ath]))} games")
print(f"{'stm/wait':>10s} {'all':>8s} {'Athena':>8s}   Athena change x1e-3 +- game SE")
for (s, w), l in zip(grid, L):
    d = (l - base)[ath]
    se = np.sqrt((np.bincount(te["game"][ath], weights=d) ** 2).sum()) / len(d)
    print(f"{s:>4.0f}/{w:<5.0f} {l.mean():8.5f} {l[ath].mean():8.5f}   {1000*d.mean():+7.2f} +- {1000*se:.2f}")
