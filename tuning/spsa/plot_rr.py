"""Plot round-robin Elo by parameter value with 90% bootstrap intervals (pair resampling).

    .../santoriniMediator/.venv/Scripts/python.exe tuning/spsa/plot_rr.py --values 0 0.1 0.2 0.3
        --runs tuning/spsa/runs/rr1 ... --out tuning/spsa/runs/gambit_lambda_elo.png
"""
import argparse
import json
import math
import random
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt


def bt(recs, V, iters=300):
    n = len(V)
    w = [[0.0] * n for _ in range(n)]
    for r in recs:
        i, j = V.index(r["a"]), V.index(r["b"])
        s = sum(r["scores"]) / 2
        w[i][j] += s
        w[j][i] += 1 - s
    g = [1.0] * n
    for _ in range(iters):
        for i in range(n):
            num = sum(w[i][j] for j in range(n) if j != i) + 0.5
            den = sum((w[i][j] + w[j][i]) / (g[i] + g[j]) for j in range(n) if j != i) + 1 / (g[i] + g[0])
            g[i] = num / den
        g = [x / g[0] for x in g]
    return [400 * math.log10(x) for x in g]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--values", type=float, nargs="+", required=True)
    ap.add_argument("--runs", nargs="+", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--label", default="wc_lambda  (0 = Kimura)")
    ap.add_argument("--boot", type=int, default=400)
    a = ap.parse_args()
    V = a.values
    recs = [json.loads(l) for r in a.runs for l in (Path(r) / "pairs.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    recs = [r for r in recs if r["a"] in V and r["b"] in V]
    recs = list({(r["start"], r["a"], r["b"]): r for r in reversed(recs)}.values())
    e = bt(recs, V)
    rnd = random.Random(1)
    B = [bt([rnd.choice(recs) for _ in recs], V) for _ in range(a.boot)]
    lo = [sorted(b[i] for b in B)[int(0.05 * a.boot)] for i in range(len(V))]
    hi = [sorted(b[i] for b in B)[int(0.95 * a.boot) - 1] for i in range(len(V))]
    fig, ax = plt.subplots(figsize=(6, 4), dpi=200)
    ax.axhline(0, color="#c3c2b7", lw=1)
    ax.errorbar(V, e, yerr=[[x - l for x, l in zip(e, lo)], [h - x for x, h in zip(e, hi)]], fmt="o-",
                color="#2a78d6", elinewidth=2, capsize=4, lw=2, ms=7)
    for x, y in zip(V[1:], e[1:]):
        ax.annotate(f"{y:+.0f}", (x, y), textcoords="offset points", xytext=(10, 4), fontsize=10)
    ax.set_xticks(V)
    ax.set_xlabel(a.label)
    ax.set_ylabel(f"Elo vs {V[0]:g}")
    ax.set_title(f"Round robin, pooled {len(recs)} pairs (90% intervals)", fontsize=11)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    ax.grid(axis="y", color="#e1e0d9", lw=0.6)
    fig.tight_layout()
    fig.savefig(a.out)
    for v, x, l, h in zip(V, e, lo, hi):
        print(f"{v:g}: {x:+.1f}  [{l:+.1f}, {h:+.1f}]")


if __name__ == "__main__":
    main()
