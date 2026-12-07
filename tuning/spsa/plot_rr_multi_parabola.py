"""plot_rr_multi.py plus a parabola per run: E(x) = a d^2 + b d with d = x - x_Fury, so it passes
through Elo 0 at the Fury setting (least squares over the other settings; exact for two).
Points: 90% intervals; band: 90% of bootstrap curves. Bootstrap resamples starts (all pairings
of a start together). Vertex reported when the fit is concave.

    .../santoriniMediator/.venv/Scripts/python.exe tuning/spsa/plot_rr_multi_parabola.py --out FILE.png
"""
import argparse
import json
import random
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from plot_rr import bt  # noqa: E402
from plot_rr_multi import RUNS, W  # noqa: E402


def fit(X, e):
    pts = [(x - X[0], y) for x, y in zip(X[1:], e[1:])]
    if len(pts) < 2:   # one setting besides the anchor: a line, no curvature yet
        return 0.0, sum(y * d for d, y in pts) / sum(d * d for d, _ in pts)
    s4 = sum(d ** 4 for d, _ in pts); s3 = sum(d ** 3 for d, _ in pts); s2 = sum(d ** 2 for d, _ in pts)
    t2 = sum(y * d ** 2 for d, y in pts); t1 = sum(y * d for d, y in pts)
    det = s4 * s2 - s3 * s3
    return (t2 * s2 - t1 * s3) / det, (s4 * t1 - s3 * t2) / det


def q(srt, p):
    return srt[min(len(srt) - 1, int(p * len(srt)))]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--boot", type=int, default=400)
    a_ = ap.parse_args()
    fig, axes = plt.subplots(1, len(RUNS), figsize=(max(7, 5 * len(RUNS)), 4.4), dpi=150, squeeze=False)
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
        cat = isinstance(X[0], str)   # categorical settings (e.g. a 2-D grid): points only, no parabola
        labels = X if cat else None
        if cat:
            X = list(range(len(V)))
        ax.axhline(0, color="#c3c2b7", lw=1)
        if recs:
            by_start = defaultdict(list)
            for r in recs:
                by_start[r["start"]].append(r)
            starts = list(by_start)
            e = bt(recs, V)
            A, Bc = fit(X, e) if not cat else (0.0, 0.0)
            rnd = random.Random(1)
            boots, curves = [], []
            for _ in range(a_.boot):
                eb = bt([r for s in (rnd.choice(starts) for _ in starts) for r in by_start[s]], V)
                boots.append(eb)
                curves.append(fit(X, eb) if not cat else (0.0, 0.0))
            lo = [q(sorted(b[i] for b in boots), 0.05) for i in range(len(V))]
            hi = [q(sorted(b[i] for b in boots), 0.95) for i in range(len(V))]
            x0, x1 = min(X), max(X)
            xs = [x0 + (x1 - x0) * k / 200 for k in range(201)]
            f = lambda aa, bb, x: aa * (x - X[0]) ** 2 + bb * (x - X[0])
            band = [sorted(f(aa, bb, x) for aa, bb in curves) for x in xs]
            if not cat:
              ax.fill_between(xs, [q(s, 0.05) for s in band], [q(s, 0.95) for s in band],
                            color="#2a78d6", alpha=0.15, lw=0)
              ax.plot(xs, [f(A, Bc, x) for x in xs], color="#2a78d6", lw=2)
            ax.errorbar(X, e, yerr=[[e[i] - lo[i] for i in range(len(V))], [hi[i] - e[i] for i in range(len(V))]],
                        fmt="o", color="#0b0b0b", elinewidth=2, capsize=4, ms=7, zorder=3)
            for i in range(1, len(V)):
                ax.annotate(f"{e[i]:+.0f}", (X[i], e[i]), textcoords="offset points", xytext=(8, 4), fontsize=9)
            line = f"{title} ({len(recs)} pairs, {len(starts)} starts): " + ", ".join(
                f"{labels[i] if cat else format(X[i], 'g')} {e[i]:+.0f} [{lo[i]:+.0f}, {hi[i]:+.0f}]" for i in range(len(V)))
            sub = ""
            if cat:
                best = max(range(1, len(V)), key=lambda i: e[i]) if len(V) > 1 else 0
                sub = f"best {labels[best]} ({e[best]:+.0f} Elo)"
            elif A < 0:
                vx = X[0] - Bc / (2 * A)
                if x0 <= vx <= x1:
                    sub = f"vertex {vx:.3g} ({f(A, Bc, vx):+.0f} Elo)"
                    ax.axvline(vx, color="#52514e", lw=1, ls=(0, (3, 3)))
                else:   # nearly flat curve: the vertex lands far outside the tested range
                    best = max((x0, x1), key=lambda x: f(A, Bc, x))
                    sub = f"no peak in range (best end {best:g}, {f(A, Bc, best):+.0f} Elo)"
            else:
                sub = "convex fit: no maximum"
            if not cat:
                conc = sum(aa < 0 for aa, _ in curves) / len(curves)
                sub += f", concave in {conc:.0%} of bootstraps"
            print(line + "; " + sub)
            ax.set_title(f"{title}: {len(recs)} pairs\n{sub}", fontsize=10)
        else:
            ax.set_title(f"{title}: no pairs yet", fontsize=10)
        if cat:
            ax.set_xticks(X, labels)
        else:
            ax.set_xticks(sorted(X))
        ax.set_xlabel(xl)
        ax.set_ylabel("Elo vs baseline")
        for s in ("top", "right"):
            ax.spines[s].set_visible(False)
        ax.grid(axis="y", color="#e1e0d9", lw=0.6)
    fig.tight_layout()
    fig.savefig(a_.out)


if __name__ == "__main__":
    main()
