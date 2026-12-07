"""Monitor several round robins at once: one panel per run, Elo vs the first value with 90%
bootstrap intervals (pair resampling), same Bradley-Terry fit as plot_rr.py / roundrobin --report.

    .../santoriniMediator/.venv/Scripts/python.exe tuning/spsa/plot_rr_multi.py --out FILE.png
"""
import argparse
import json
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from plot_rr import bt  # noqa: E402

W = Path("C:/santorini/worktrees")
# (title, run dirs pooled, values as stored in pairs.jsonl, x positions, x label)
RUNS = [
    ("Fiesta (Crimson on Laber)", ["crimson/tuning/spsa/runs/rr_crimson_fury_noA", "crimson/tuning/spsa/runs/rr_crimson_l1",
                                   "crimson/tuning/spsa/runs/rr_crimson_l2"],
     [1.0, 0.25, 0.38, 0.5, 0.75], [1, 0.25, 0.38, 0.5, 0.75],   # 0.75 no longer played; its pairs still count
     "semi_trap_factor  (1 = Laber)"),
]
# Fiesta up/level split: plot_fiesta_split.py (heatmap).
# Finished: Fiesta single factor (rr_crimson_fury_noA + rr_crimson_l1 + rr_crimson_l2, values 1 .25 .38 .5 .75), Laber (laber/tuning/spsa/runs/rr_laber3..6), Godkiller 60 s (qescape/tuning/spsa/runs/rr_godkiller_t60),
# Kingslayer (tailored/tuning/spsa/runs/rr_grass_fury_noA + rr_grass_l1, values 0 2 2.5 3.75 5 10).


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--boot", type=int, default=400)
    a = ap.parse_args()
    fig, axes = plt.subplots(1, len(RUNS), figsize=(max(7, 5 * len(RUNS)), 4.2), dpi=150, squeeze=False)
    axes = axes[0]
    for ax, (title, runs, V, X, xl) in zip(axes, RUNS):
        recs = [json.loads(l) for r in runs if (W / r / "pairs.jsonl").exists()
                for l in (W / r / "pairs.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
        recs = [r for r in recs if r["a"] in V and r["b"] in V]
        recs = list({(r["start"], r["a"], r["b"]): r for r in reversed(recs)}.values())
        # a value with no pairs yet would sit at 0 Elo (the prior's draw vs the anchor): leave it out
        seen = {r["a"] for r in recs} | {r["b"] for r in recs}
        keep = [i for i in range(len(V)) if i == 0 or V[i] in seen]
        V, X = [V[i] for i in keep], [X[i] for i in keep]
        ax.axhline(0, color="#c3c2b7", lw=1)
        if recs:
            e = bt(recs, V)
            rnd = random.Random(1)
            B = [bt([rnd.choice(recs) for _ in recs], V) for _ in range(a.boot)]
            lo = [sorted(b[i] for b in B)[int(0.05 * a.boot)] for i in range(len(V))]
            hi = [sorted(b[i] for b in B)[int(0.95 * a.boot) - 1] for i in range(len(V))]
            order = sorted(range(len(V)), key=lambda i: X[i])
            xs = [X[i] for i in order]
            ax.errorbar(xs, [e[i] for i in order],
                        yerr=[[e[i] - lo[i] for i in order], [hi[i] - e[i] for i in order]],
                        fmt="o-", color="#2a78d6", elinewidth=2, capsize=4, lw=2, ms=7)
            ax.plot([X[0]], [0], "s", color="#444", ms=8, zorder=5)
            for i in range(1, len(V)):
                ax.annotate(f"{e[i]:+.0f}", (X[i], e[i]), textcoords="offset points", xytext=(8, 4), fontsize=9)
            print(f"{title} ({len(recs)} pairs): " + ", ".join(
                f"{X[i]:g} {e[i]:+.0f} [{lo[i]:+.0f}, {hi[i]:+.0f}]" for i in order))
        ax.set_xticks(sorted(X))
        ax.set_xlabel(xl)
        ax.set_ylabel("Elo vs Fury")
        ax.set_title(f"{title}: {len(recs)} pairs (90% intervals)", fontsize=11)
        for s in ("top", "right"):
            ax.spines[s].set_visible(False)
        ax.grid(axis="y", color="#e1e0d9", lw=0.6)
    fig.tight_layout()
    fig.savefig(a.out)


if __name__ == "__main__":
    main()
