"""Nice cheap probe: does a bonus for Athena having a climb available add information to Fiesta's
q-search value? Logistic fit of side-to-move win on Fiesta q/400 + god offsets (+ candidate
Athena features), fitted on the Fury self-play set (qsearch-autopsy lab/) and scored on the fresh
Dec 6 set (lab/fresh/), exactly like the Viper/Traveler probes. Features are signed for the side
to move: +x when Athena is to move, -x when Athena is waiting.

"Climb" = a worker of Athena's with an empty, non-dome neighbour exactly one level up (to h1/h2;
a step to h3 is a win and is already in Fiesta's nh2 term, reported separately).
Usage: python athena_climb_fit.py"""
import sys
from pathlib import Path

import numpy as np

LAB = Path("C:/santorini/worktrees/qsearch-autopsy/lab")
sys.path.insert(0, str(LAB))
from features import load, design, fit_logistic, predict, ll  # noqa: E402

ATHENA = "2"
NB = [[r2 * 5 + c2 for r2 in range(max(0, r - 1), min(5, r + 2)) for c2 in range(max(0, c - 1), min(5, c + 2))
       if (r2, c2) != (r, c)] for r in range(5) for c in range(5)]


def feats(folder: Path) -> dict:
    rows = [l.split()[0] for l in (folder / "positions.txt").read_text().splitlines() if l.strip()]
    out = {k: np.zeros(len(rows)) for k in
           ("ath_stm", "ath_wait", "can_stm", "can_wait", "nw_stm", "nw_wait", "nsq_stm", "nsq_wait",
            "win_stm", "win_wait", "flag")}
    for i, p in enumerate(rows):
        g = (p[51], p[52])
        if ATHENA not in g:
            continue
        h = [int(p[2 * s]) for s in range(25)]
        occ = [p[2 * s + 1] for s in range(25)]
        gray_tm = p[50] == "0"
        ath_gray = g[0] == ATHENA  # (Athena mirror: both sides counted, they cancel in the sign)
        for side_gray in (True, False):
            if (g[0] if side_gray else g[1]) != ATHENA:
                continue
            me = "G" if side_gray else "B"
            stm = side_gray == gray_tm
            nw = nsq = win = 0
            for s in range(25):
                if occ[s] != me:
                    continue
                ups = [n for n in NB[s] if occ[n] == "N" and h[n] == h[s] + 1 and h[n] <= 2]
                wins = [n for n in NB[s] if occ[n] == "N" and h[n] == 3 and h[s] == 2]
                nw += bool(ups); nsq += len(ups); win += bool(wins)
            sign = 1 if stm else -1
            suf = "stm" if stm else "wait"
            out["ath_" + suf][i] += sign
            out["can_" + suf][i] += sign * (nw > 0)
            out["nw_" + suf][i] += sign * nw
            out["nsq_" + suf][i] += sign * nsq
            out["win_" + suf][i] += sign * (win > 0)
        # Athena's ban is on the side to move: it cannot climb now (eval ignores this today).
        if p[53] == "1":
            out["flag"][i] = -1.0
    return out


def main():
    tr, te = load(LAB), load(LAB / "fresh")
    ftr, fte = feats(LAB), feats(LAB / "fresh")
    gods = sorted(set(tr["stm_god"]) | set(te["stm_god"]))[1:]
    Xtr0, Xte0 = design(tr, "fq", False, gods), design(te, "fq", False, gods)
    ath_te = (fte["ath_stm"] != 0) | (fte["ath_wait"] != 0)
    print(f"train {len(tr['y'])}, test {len(te['y'])} positions; Athena in {ath_te.mean():.1%} of test "
          f"({ath_te.sum()}); Athena has a climb: to move {np.mean(fte['can_stm'] != 0):.1%}, "
          f"waiting {np.mean(fte['can_wait'] != 0):.1%} of test; ban active {np.mean(fte['flag'] != 0):.1%}")
    w0 = fit_logistic(Xtr0, tr["y"])
    p0 = predict(Xte0, w0)
    base, base_a = ll(p0, te["y"]), ll(p0[ath_te], te["y"][ath_te])
    print(f"{'model':34s} {'all':>8s} {'Athena':>8s}  weights in Fiesta points (x400/q coef)")
    print(f"{'Fiesta q + gods':34s} {base:8.5f} {base_a:8.5f}")
    models = {
        "can climb (one flag)": [("can_stm", "can_wait")],
        "can climb, stm / waiting": [("can_stm",), ("can_wait",)],
        "climbing workers, stm / waiting": [("nw_stm",), ("nw_wait",)],
        "climb squares, stm / waiting": [("nsq_stm",), ("nsq_wait",)],
        "can + squares, stm / waiting": [("can_stm",), ("can_wait",), ("nsq_stm",), ("nsq_wait",)],
        "ban active (side to move)": [("flag",)],
        "can climb s/w + ban": [("can_stm",), ("can_wait",), ("flag",)],
    }
    game = te["game"]
    for name, groups in models.items():
        add_tr = np.stack([sum(ftr[k] for k in g) for g in groups], 1)
        add_te = np.stack([sum(fte[k] for k in g) for g in groups], 1)
        w = fit_logistic(np.hstack([Xtr0, add_tr]), tr["y"])
        p = predict(np.hstack([Xte0, add_te]), w)
        # game-clustered SE of the test loss change
        d = (-(te["y"] * np.log(np.clip(p, 1e-6, 1)) + (1 - te["y"]) * np.log(np.clip(1 - p, 1e-6, 1)))
             + (te["y"] * np.log(np.clip(p0, 1e-6, 1)) + (1 - te["y"]) * np.log(np.clip(1 - p0, 1e-6, 1))))
        per_game = np.bincount(game, weights=d)
        se = np.sqrt((per_game ** 2).sum()) / len(d)
        pts = " ".join(f"{400 * x / w[1]:+.0f}" for x in w[-len(groups):])
        print(f"{name:34s} {ll(p, te['y']):8.5f} {ll(p[ath_te], te['y'][ath_te]):8.5f}  {pts}   "
              f"(all: {1000 * d.mean():+.3f} +- {1000 * se:.3f} x1e-3)")


if __name__ == "__main__":
    main()
