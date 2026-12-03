"""Parabola E(m) = a m^2 + b m through Elo(0)=0, least squares over the other settings (exact for
two), with bootstrap over starts. Usage: parabola_fury.py SETTINGS.json OUT.png RUN [RUN...]"""
import json, math, random, sys
from collections import defaultdict
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
settings, out, runs = sys.argv[1], sys.argv[2], sys.argv[3:]
grid = json.load(open(settings)); vals = list(grid); xs = [grid[v]["pan_drop_mult"] for v in vals]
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
def fit(e):   # least squares a m^2 + b m over the nonzero settings
    pts = [(x, y) for x, y in zip(xs, e) if x]
    s4 = sum(x**4 for x, _ in pts); s3 = sum(x**3 for x, _ in pts); s2 = sum(x**2 for x, _ in pts)
    t2 = sum(y * x**2 for x, y in pts); t1 = sum(y * x for x, y in pts)
    det = s4 * s2 - s3 * s3
    return (t2 * s2 - t1 * s3) / det, (s4 * t1 - s3 * t2) / det
by_start = defaultdict(list)
for r in recs: by_start[r["start"]].append(r)
starts = list(by_start); est = bt(recs); a, b = fit(est)
vtx = -b/(2*a) if a < 0 else float("inf")
print(f"{len(recs)} pairs; Elo " + ", ".join(f"{e:+.0f} @{x:g}" for x, e in zip(xs, est)) + f"; E(m) = {a:.6f} m^2 + {b:.4f} m")
print(f"vertex m* = {vtx:.0f}, peak {a*vtx*vtx + b*vtx:+.0f} Elo" if a < 0 else "convex: no maximum")
rng = random.Random(1); vs = []; curves = []; elos = []
for _ in range(1000):
    e = bt([r for s in (rng.choice(starts) for _ in starts) for r in by_start[s]])
    elos.append(e)
    aa, bb = fit(e); curves.append((aa, bb))
    vs.append(-bb/(2*aa) if aa < 0 else float("inf"))
vs.sort(); conc = sum(v != float("inf") for v in vs)/len(vs)
fin = [v for v in vs if v != float("inf")]
print(f"bootstrap: concave in {conc:.0%}; vertex median {fin[len(fin)//2]:.0f}, "
      f"50% [{vs[250]:.0f}, {vs[750]:.0f}], 90% [{vs[50]:.0f}, {vs[950]:.0f}] (inf = still rising)")
print(f"P(vertex < 200) = {sum(v < 200 for v in vs)/len(vs):.2f}, P(vertex > 300) = {sum(v > 300 for v in vs)/len(vs):.2f}")

ink, ink2, blue, grid = "#0b0b0b", "#52514e", "#2a78d6", "#e4e3df"
fig, ax = plt.subplots(figsize=(6.4, 4.2), dpi=200)
fig.patch.set_facecolor("#fcfcfb"); ax.set_facecolor("#fcfcfb")
ms = [i*2 for i in range(176)]
lo = [sorted(aa*m*m + bb*m for aa, bb in curves)[50] for m in ms]
hi = [sorted(aa*m*m + bb*m for aa, bb in curves)[949] for m in ms]
ax.fill_between(ms, lo, hi, color=blue, alpha=0.15, lw=0, zorder=1)
ax.plot(ms, [a*m*m + b*m for m in ms], color=blue, lw=2, zorder=2)
for i, x in enumerate(xs[1:], start=1):
    srt = sorted(e[i] for e in elos); lo95, hi95 = srt[25], srt[974]
    ax.plot([x, x], [lo95, hi95], color=ink, lw=2, solid_capstyle="round", zorder=2.5)
    ax.annotate(f"{est[i]:+.0f}  [{lo95:+.0f}, {hi95:+.0f}]", (x, est[i]), xytext=(10, -14),
                textcoords="offset points", fontsize=9, color=ink)
    print(f"{vals[i]}: {est[i]:+.0f} [{lo95:+.0f}, {hi95:+.0f}]")
ax.scatter(xs, est, s=70, color=ink, edgecolor="#fcfcfb", linewidth=2, zorder=3)
ax.axhline(0, color=ink2, lw=1, zorder=1)
if a < 0 and vtx < 350:
    ax.axvline(vtx, color=ink2, lw=1, ls=(0, (3, 3)))
    ax.annotate(f"vertex {vtx:.0f}  ({a*vtx*vtx + b*vtx:+.0f} Elo)", (vtx, a*vtx*vtx + b*vtx),
                xytext=(-8, 26), textcoords="offset points", fontsize=9, color=ink, ha="right")
ax.set_xlabel("pan_drop_mult (power 1.15)", color=ink2, fontsize=9)
ax.set_ylabel("Elo vs Gambit, Pan games", color=ink2, fontsize=9)
ax.tick_params(colors=ink2, labelsize=9, length=0)
ax.yaxis.grid(True, color=grid, lw=1); ax.set_axisbelow(True)
for s in ax.spines.values(): s.set_visible(False)
ax.set_title(f"Parabola through {' / '.join(f'{x:g}' for x in xs)} ({len(recs)} pairs), points: 95% intervals; band: 90%", color=ink, fontsize=10, loc="left")
fig.tight_layout(); fig.savefig(out)
