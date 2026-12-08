"""Nice with Lord (Davi 10.0.0, raw value head) as the oracle.

Part 1: Athena feature fits next to Fiesta's q-search value + god offsets, target = Lord's win
probability (soft label, (v+1)/2, side to move) instead of the game result; weights in Fiesta points,
shown beside the same fit on game results. Fitted on the Fury self-play set, scored on the fresh set.
Part 2: nice.exe settings (q-search value with the term inside), each scored two ways on the fresh
set, after its own calibration (scale + god offsets) on the train set: game-result log loss, and
divergence from Lord (cross entropy minus Lord's entropy, i.e. KL). Athena-game subset, x1e-3, with
game-clustered SE vs Fiesta.
Usage: python lord_fit.py <nice.exe> name=opt:v,opt:v ..."""
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from athena_climb_fit import LAB, feats  # noqa: E402
from features import load, design, fit_logistic, predict  # noqa: E402

tr, te = load(LAB), load(LAB / "fresh")
tr["lord"] = (np.loadtxt(HERE / "lord/train_values.txt") + 1) / 2
te["lord"] = (np.loadtxt(HERE / "lord/fresh_values.txt") + 1) / 2
gods = sorted(set(tr["stm_god"]) | set(te["stm_god"]))[1:]
ath = (te["stm_god"] == "2") | (te["opp_god"] == "2")
EPS = 1e-6


def xent(p, t):
    p = np.clip(p, EPS, 1 - EPS)
    return -(t * np.log(p) + (1 - t) * np.log(1 - p))


ENT = xent(np.clip(te["lord"], EPS, 1 - EPS), te["lord"])   # Lord's own entropy: KL = xent - ENT


def se_vs(d, mask):
    d = d[mask]
    return 1000 * d.mean(), 1000 * np.sqrt((np.bincount(te["game"][mask], weights=d) ** 2).sum()) / len(d)


def part1():
    ftr, fte = feats(LAB), feats(LAB / "fresh")
    for f in (ftr, fte):
        f["more_stm"], f["more_wait"] = f["nsq_stm"] - f["can_stm"], f["nsq_wait"] - f["can_wait"]
    X0tr, X0te = design(tr, "fq", False, gods), design(te, "fq", False, gods)
    base = {}
    for tgt in ("y", "lord"):
        p0 = predict(X0te, fit_logistic(X0tr, tr[tgt]))
        base[tgt] = p0
    print("Part 1: Python feature fits (Fiesta points; stm / waiting), target game result vs Lord")
    print(f"{'model':28s} {'fit on results':>26s} {'fit on Lord':>26s}   Lord KL change on Athena x1e-3")
    models = {
        "per square": [("nsq_stm",), ("nsq_wait",)],
        "can climb (flag)": [("can_stm",), ("can_wait",)],
        "first + more": [("can_stm",), ("can_wait",), ("more_stm",), ("more_wait",)],
        "ban (side to move)": [("flag",)],
        "per square + ban": [("nsq_stm",), ("nsq_wait",), ("flag",)],
    }
    for name, groups in models.items():
        A = np.stack([sum(ftr[k] for k in g) for g in groups], 1)
        B = np.stack([sum(fte[k] for k in g) for g in groups], 1)
        cols = []
        for tgt in ("y", "lord"):
            w = fit_logistic(np.hstack([X0tr, A]), tr[tgt])
            cols.append(" ".join(f"{400 * x / w[1]:+.0f}" for x in w[-len(groups):]))
            if tgt == "lord":
                p = predict(np.hstack([X0te, B]), w)
                m, s = se_vs(xent(p, te["lord"]) - xent(base["lord"], te["lord"]), ath)
        print(f"{name:28s} {cols[0]:>26s} {cols[1]:>26s}   {m:+.2f} +- {s:.2f}")


def q(folder, opts):
    pos = [l.split()[0] for l in (folder / "positions.txt").read_text().splitlines() if l.strip()]
    inp = "".join(f"setoption name {k} value {v}\n" for k, v in opts)
    inp += "".join(f"position {p}\nevalq\n" for p in pos) + "quit\n"
    out = subprocess.run([sys.argv[1]], input=inp, capture_output=True, text=True).stdout
    return np.array([float(l.split()[4]) for l in out.splitlines() if l.startswith("info static")])


def score(setting):
    opts = setting[1]
    Xtr = design(dict(tr, fq=q(LAB, opts)), "fq", False, gods)
    Xte = design(dict(te, fq=q(LAB / "fresh", opts)), "fq", False, gods)
    p_game = predict(Xte, fit_logistic(Xtr, tr["y"]))
    p_lord = predict(Xte, fit_logistic(Xtr, tr["lord"]))
    return xent(p_game, te["y"]), xent(p_lord, te["lord"]) - ENT


def part2():
    grid = [("fiesta", [])] + [(a.split("=", 1)[0], [o.split(":") for o in a.split("=", 1)[1].split(",")])
                               for a in sys.argv[2:]]
    with ThreadPoolExecutor(6) as pool:
        S = list(pool.map(score, grid))
    g0, k0 = S[0]
    print(f"\nPart 2: engine q-search probe, fresh set, Athena games ({ath.sum()} positions)")
    print(f"{'setting':>16s} {'game LL':>8s} {'change':>15s} {'Lord KL':>8s} {'change':>15s}")
    for (name, _), (g, k) in zip(grid, S):
        mg, sg = se_vs(g - g0, ath)
        mk, sk = se_vs(k - k0, ath)
        print(f"{name:>16s} {g[ath].mean():8.5f} {mg:+7.2f} +- {sg:4.2f} {k[ath].mean():8.5f} {mk:+7.2f} +- {sk:4.2f}")


if __name__ == "__main__":
    # Lord's own quality on game results (calibrated on train), for reference
    z = lambda d: np.arctanh(np.clip(2 * d["lord"] - 1, -0.999, 0.999))[:, None]
    X1, X2 = np.hstack([np.ones((len(tr["y"]), 1)), z(tr)]), np.hstack([np.ones((len(te["y"]), 1)), z(te)])
    pl = predict(X2, fit_logistic(X1, tr["y"]))
    print(f"Lord as a predictor of game results (fresh set): all {xent(pl, te['y']).mean():.5f}, "
          f"Athena {xent(pl, te['y'])[ath].mean():.5f}\n")
    part1()
    if len(sys.argv) > 2:
        part2()
