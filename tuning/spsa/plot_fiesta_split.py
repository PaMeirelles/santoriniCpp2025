"""Fiesta up/level split: heatmap of Elo vs Laber (up = level = 1) per (up, level) cell, with 90%
intervals from a start-clustered bootstrap and the pairs behind each cell.

    .../santoriniMediator/.venv/Scripts/python.exe tuning/spsa/plot_fiesta_split.py --out FILE.png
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
from matplotlib.colors import LinearSegmentedColormap, TwoSlopeNorm
from plot_rr import bt  # noqa: E402

RUNS = [Path(__file__).resolve().parent / "runs" / r for r in ("rr_fiesta_equal_as_split", "rr_fiesta_split1", "rr_fiesta_split2")]
UPS, LEVELS = [0.25, 0.5], [0.25, 0.5]
NAME = lambda u, l: f"u{round(u * 100)}l{round(l * 100)}"
V = ["base"] + [NAME(u, l) for u in UPS for l in LEVELS]
INK, INK2, SURFACE = "#0b0b0b", "#52514e", "#ffffff"
CMAP = LinearSegmentedColormap.from_list("div", ["#ec4647", "#efefef", "#257de0"])   # red - gray - blue


def q(srt, p):
    return srt[min(len(srt) - 1, int(p * len(srt)))]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--boot", type=int, default=400)
    a = ap.parse_args()
    recs = [json.loads(l) for r in RUNS if (r / "pairs.jsonl").exists()
            for l in (r / "pairs.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    recs = [r for r in recs if r["a"] in V and r["b"] in V]
    recs = list({(r["start"], r["a"], r["b"]): r for r in reversed(recs)}.values())
    played = defaultdict(int)
    for r in recs:
        played[r["a"]] += 1
        played[r["b"]] += 1
    vals = [v for v in V if v == "base" or played[v]]
    by_start = defaultdict(list)
    for r in recs:
        by_start[r["start"]].append(r)
    starts = list(by_start)
    e = dict(zip(vals, bt(recs, vals)))
    rnd = random.Random(1)
    B = [dict(zip(vals, bt([r for s in (rnd.choice(starts) for _ in starts) for r in by_start[s]], vals)))
         for _ in range(a.boot)]
    ci = {v: (q(sorted(b[v] for b in B), 0.05), q(sorted(b[v] for b in B), 0.95)) for v in vals}

    fig, ax = plt.subplots(figsize=(6.4, 5.4), dpi=170)
    fig.patch.set_facecolor(SURFACE)
    lim = max([40] + [abs(e[v]) for v in vals if v != "base"])
    norm = TwoSlopeNorm(vmin=-lim, vcenter=0, vmax=lim)
    for i, l in enumerate(LEVELS):          # rows: level (top = 0.25)
        for j, u in enumerate(UPS):         # columns: up
            v = NAME(u, l)
            x, y = j, len(LEVELS) - 1 - i
            if v in e:
                ax.add_patch(plt.Rectangle((x, y), 1, 1, color=CMAP(norm(e[v])), ec=SURFACE, lw=4))
                lo, hi = ci[v]
                ax.text(x + 0.5, y + 0.58, f"{e[v]:+.0f}", ha="center", va="center", fontsize=24, color=INK,
                        fontweight="bold")
                ax.text(x + 0.5, y + 0.33, f"[{lo:+.0f}, {hi:+.0f}]", ha="center", va="center", fontsize=11,
                        color=INK)
                ax.text(x + 0.5, y + 0.15, f"{played[v]} pairs", ha="center", va="center", fontsize=9, color=INK2)
            else:
                ax.add_patch(plt.Rectangle((x, y), 1, 1, color="#f6f6f4", ec=SURFACE, lw=4))
                ax.text(x + 0.5, y + 0.5, "no pairs yet", ha="center", va="center", fontsize=11, color=INK2)
    ax.set_xlim(0, len(UPS))
    ax.set_ylim(0, len(LEVELS))
    ax.set_xticks([j + 0.5 for j in range(len(UPS))], [f"{u:g}" for u in UPS])
    ax.set_yticks([len(LEVELS) - 1 - i + 0.5 for i in range(len(LEVELS))], [f"{l:g}" for l in LEVELS])
    ax.set_xlabel("semi_trap_factor_up", color=INK2)
    ax.set_ylabel("semi_trap_factor_level", color=INK2)
    ax.tick_params(colors=INK2, length=0, labelsize=11)
    for s in ax.spines.values():
        s.set_visible(False)
    ax.set_aspect("equal")
    ax.set_title(f"Fiesta split: Elo vs Laber, 90% intervals\n{len(recs)} pairs over {len(starts)} starts",
                 color=INK, fontsize=11, loc="left")
    fig.tight_layout()
    fig.savefig(a.out, facecolor=SURFACE)
    for v in vals[1:]:
        print(f"{v}: {e[v]:+.0f} [{ci[v][0]:+.0f}, {ci[v][1]:+.0f}] ({played[v]} pairs)")


if __name__ == "__main__":
    main()
