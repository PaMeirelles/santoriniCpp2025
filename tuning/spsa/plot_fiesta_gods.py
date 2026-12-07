"""Fiesta per god: Elo vs Laber in head-to-head pairs, for factor 0.5 (single-factor runs + the split
grid's u50l50) and for all discounted settings pooled. A pair counts for both gods of its matchup
(once in mirrors). 90% intervals by resampling starts.

    .../santoriniMediator/.venv/Scripts/python.exe tuning/spsa/plot_fiesta_gods.py --out FILE.png
"""
import argparse, json, math, random, sys
from collections import defaultdict
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
sys.path.insert(0, "C:/Users/rafae/PycharmProjects/santoriniMediator")
from play.series import GOD_NAMES  # noqa: E402

RUNS = Path(__file__).resolve().parent / "runs"
REN = {"base": 1.0, "u25l25": 0.25, "u50l50": 0.5, "u25l50": "u25l50", "u50l25": "u50l25"}


def load():
    rs = [json.loads(l) for d in ("rr_crimson_fury_noA", "rr_crimson_l1", "rr_crimson_l2")
          for l in (RUNS / d / "pairs.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    rs += [dict(r, a=REN[r["a"]], b=REN[r["b"]]) for d in ("rr_fiesta_split1", "rr_fiesta_split2")
           for r in map(json.loads, (RUNS / d / "pairs.jsonl").read_text(encoding="utf-8").splitlines())]
    return list({(r["start"], str(r["a"]), str(r["b"])): r for r in reversed(rs)}.values())


def vs_base(recs, which):
    out = []   # (start, score of the setting)
    for r in recs:
        if 1.0 not in (r["a"], r["b"]) or r["a"] == r["b"]:
            continue
        v = r["b"] if r["a"] == 1.0 else r["a"]
        if which != "any" and v != which:
            continue
        s = sum(r["scores"]) / 2
        out.append((r["start"], 1 - s if r["a"] == 1.0 else s))
    return out


def elo(xs):
    if not xs:
        return float("nan")
    m = min(max(sum(xs) / len(xs), 0.01), 0.99)
    return -400 * math.log10(1 / m - 1)


def stats(pairs, rnd, B=1000):
    by = defaultdict(list)
    for st, s in pairs:
        by[st].append(s)
    starts = list(by)
    e = elo([s for _, s in pairs])
    boots = sorted(elo([s for st in (rnd.choice(starts) for _ in starts) for s in by[st]]) for _ in range(B))
    return e, boots[int(0.05 * B)], boots[int(0.95 * B) - 1], len(pairs), len(starts)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    recs = load()
    series = [("factor 0.5", 0.5, "#257de0"), ("any discount (pooled)", "any", "#f47230")]
    gods = sorted({g for r in recs for g in r["start"][51:53]}, key=lambda g: GOD_NAMES[g])
    rows = {}
    for name, which, _ in series:
        pairs = vs_base(recs, which)
        rnd = random.Random(3)
        rows[name] = {g: stats([p for p in pairs if g in p[0][51:53]], rnd) for g in gods}
        rows[name]["All"] = stats(pairs, rnd)
    labels = ["All"] + gods
    fig, ax = plt.subplots(figsize=(7.5, 6.2), dpi=160)
    for k, (name, _, col) in enumerate(series):
        for i, g in enumerate(labels):
            e, lo, hi, n, ns = rows[name][g]
            y = len(labels) - 1 - i + (0.18 if k == 0 else -0.18)
            ax.plot([lo, hi], [y, y], color=col, lw=2, solid_capstyle="round")
            ax.plot([e], [y], "o", color=col, ms=7, mec="#ffffff", mew=1.5, label=name if i == 0 else None)
            ax.annotate(f"{e:+.0f}  ({n})", (hi, y), xytext=(6, -3), textcoords="offset points", fontsize=8,
                        color="#52514e")
    ax.axvline(0, color="#52514e", lw=1)
    ax.set_yticks(range(len(labels)), [GOD_NAMES.get(g, g) for g in reversed(labels)])
    ax.set_xlabel("Elo vs Laber (90% interval, start resampling); (n) = pairs", color="#52514e")
    ax.tick_params(colors="#52514e", length=0)
    for s in ("top", "right", "left"):
        ax.spines[s].set_visible(False)
    ax.grid(axis="x", color="#e4e3df", lw=0.8)
    ax.set_axisbelow(True)
    ax.legend(frameon=False, loc="lower right", bbox_to_anchor=(1.0, 1.0), ncol=2, fontsize=9)
    ax.set_title("Fiesta per god", loc="left", fontsize=11)
    fig.tight_layout()
    fig.savefig(a.out)
    for g in labels:
        print(f"{GOD_NAMES.get(g, g):12s} " + "   ".join(
            f"{name}: {rows[name][g][0]:+.0f} [{rows[name][g][1]:+.0f}, {rows[name][g][2]:+.0f}] n={rows[name][g][3]}/{rows[name][g][4]}st"
            for name, _, _ in series))


if __name__ == "__main__":
    main()
