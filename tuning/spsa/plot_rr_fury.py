"""Fury round robin: Bradley-Terry Elo per setting (anchored at the first) with 95% bootstrap intervals
(resampling starts, all pairings of a start together).
Usage: plot_rr_fury.py SETTINGS.json OUT.png RUN_DIR [RUN_DIR ...]  (runs are pooled, deduped by start+pairing)"""
import json, math, random, sys
from collections import defaultdict
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt

settings, out, runs = sys.argv[1], sys.argv[2], sys.argv[3:]
grid = json.load(open(settings)); vals = list(grid)
names = [f"{grid[v]['pan_drop_mult']:g}" + ("\n(Gambit)" if grid[v]["pan_drop_mult"] == 0 else "") for v in vals]
recs = [json.loads(l) for run in runs for l in open(f"{run}/pairs.jsonl") if l.strip()]
recs = [r for r in recs if r["a"] in vals and r["b"] in vals]
recs = list({(r["start"], r["a"], r["b"]): r for r in recs}.values())
def bt(rs):
    n = len(vals); w = [[0.0]*n for _ in range(n)]
    for r in rs:
        i, j = vals.index(r["a"]), vals.index(r["b"]); s = sum(r["scores"])/2
        w[i][j] += s; w[j][i] += 1-s
    g = [1.0]*n
    for _ in range(500):
        for i in range(n):
            num = sum(w[i][j] for j in range(n) if j != i) + 0.5
            den = sum((w[i][j]+w[j][i])/(g[i]+g[j]) for j in range(n) if j != i) + 1/(g[i]+g[0])
            g[i] = num/den
        g = [x/g[0] for x in g]
    return [400*math.log10(x) for x in g]
by_start = defaultdict(list)
for r in recs: by_start[r["start"]].append(r)
starts = list(by_start)
est = bt(recs)
rng = random.Random(1); boots = []
for _ in range(1000):
    rs = [r for s in (rng.choice(starts) for _ in starts) for r in by_start[s]]
    boots.append(bt(rs))
lo = [sorted(b[i] for b in boots)[25] for i in range(len(vals))]
hi = [sorted(b[i] for b in boots)[974] for i in range(len(vals))]
for i in range(len(vals)): print(f"{vals[i]}: {est[i]:+.0f} [{lo[i]:+.0f}, {hi[i]:+.0f}]")
best = [0]*len(vals)
for b in boots: best[max(range(len(vals)), key=lambda i: b[i])] += 1
print("P(best): " + ", ".join(f"{v} {c/len(boots):.2f}" for v, c in zip(vals, best)))

ink, ink2, blue, grid = "#0b0b0b", "#52514e", "#2a78d6", "#e4e3df"
fig, ax = plt.subplots(figsize=(6.4, 4.2), dpi=200)
fig.patch.set_facecolor("#fcfcfb"); ax.set_facecolor("#fcfcfb")
x = list(range(len(vals)))
ax.axhline(0, color=ink2, lw=1, zorder=1)
for i in x:
    ax.plot([i, i], [lo[i], hi[i]], color=blue, lw=2, solid_capstyle="round", zorder=2)
ax.scatter(x, est, s=70, color=blue, edgecolor="#fcfcfb", linewidth=2, zorder=3)
for i in x:
    lbl = "anchor" if i == 0 else f"{est[i]:+.0f}  [{lo[i]:+.0f}, {hi[i]:+.0f}]"
    ax.annotate(lbl, (i, est[i]), xytext=(10, 0), textcoords="offset points", va="center", fontsize=9, color=ink)
ax.set_xticks(x, names, color=ink2, fontsize=9); ax.set_xlim(-0.4, len(vals) - 0.1)
ax.set_xlabel("pan_drop_mult (power 1.15)", color=ink2, fontsize=9)
ax.set_ylabel("Elo vs Gambit, Pan games", color=ink2, fontsize=9)
ax.tick_params(colors=ink2, labelsize=9, length=0)
ax.yaxis.grid(True, color=grid, lw=1); ax.set_axisbelow(True)
for s in ax.spines.values(): s.set_visible(False)
ax.set_title(f"Fury round robin: {len(recs)} pairs, 95% bootstrap intervals", color=ink, fontsize=10, loc="left")
fig.tight_layout(); fig.savefig(out)
