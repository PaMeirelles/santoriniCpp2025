"""Fury grid: pooled pair scores by multiplier and by power, plus direct power-vs-power and
mult-vs-mult head-to-heads where the other factor is equal. Usage: grid_marginals.py RUN_DIR"""
import json, math, sys
from collections import defaultdict
recs = [json.loads(l) for l in open(f"{sys.argv[1]}/pairs.jsonl") if l.strip()]
def parse(s):
    if s == "m0": return 0, None
    m, p = s[1:].split("p"); return int(m), float(p)
pts = defaultdict(lambda: [0.0, 0])
same_mult = defaultdict(lambda: [0.0, 0])   # (pa,pb) power a vs power b, equal mult
same_pow = defaultdict(lambda: [0.0, 0])    # (ma,mb) mult a vs mult b, equal power
for r in recs:
    s = sum(r["scores"]) / 2
    for side, sc in ((r["a"], s), (r["b"], 1 - s)):
        pts[side][0] += sc; pts[side][1] += 1
    (ma, pa), (mb, pb) = parse(r["a"]), parse(r["b"])
    if ma == mb and ma:
        k = tuple(sorted((pa, pb))); same_mult[k][0] += s if pa == k[0] else 1 - s; same_mult[k][1] += 1
    if pa == pb and pa is not None:
        k = tuple(sorted((ma, mb))); same_pow[k][0] += s if ma == k[0] else 1 - s; same_pow[k][1] += 1
def line(name, v):
    w, n = v
    if not n: return f"{name}: no pairs"
    sc = w / n; se = 0.5 / math.sqrt(n)
    return f"{name}: {w:.1f}/{n} = {100*sc:.0f}%  (z {(sc-0.5)/se:+.1f})"
print(f"{len(recs)} pairs")
print("by multiplier (pooled over power, all opponents):")
for m in (0, 100, 200, 300):
    v = [sum(pts[k][i] for k in pts if parse(k)[0] == m) for i in (0, 1)]; print("  " + line(f"mult {m}", v))
print("by power (pooled over mult 100-300):")
for p in (1.0, 1.5, 2.0):
    v = [sum(pts[k][i] for k in pts if parse(k)[1] == p) for i in (0, 1)]; print("  " + line(f"power {p:g}", v))
print("power vs power at equal mult (row = first power's score):")
for k, v in sorted(same_mult.items()): print("  " + line(f"p{k[0]:g} vs p{k[1]:g}", v))
print("mult vs mult at equal power (row = lower mult's score):")
for k, v in sorted(same_pow.items()): print("  " + line(f"m{k[0]} vs m{k[1]}", v))
print("vs m0 (row = setting's score against mult 0):")
for k in sorted(pts, key=lambda s: parse(s)[0] * 10 + (parse(s)[1] or 0)):
    if k == "m0": continue
    v = [0.0, 0]
    for r in recs:
        if {r["a"], r["b"]} == {k, "m0"}:
            s = sum(r["scores"]) / 2; v[0] += s if r["a"] == k else 1 - s; v[1] += 1
    print("  " + line(k, v))
print("power within each multiplier (setting's score vs all opponents):")
for m in (100, 200, 300):
    print(f"  mult {m}: " + "   ".join(line(f"p{p:g}", pts[f'm{m}p{p:g}']) for p in (1, 1.5, 2)))
for x, y in (("m100p2", "m200p1"), ("m200p2", "m300p1.5")):
    v = [0.0, 0]
    for r in recs:
        if {r["a"], r["b"]} == {x, y}:
            s = sum(r["scores"]) / 2; v[0] += s if r["a"] == x else 1 - s; v[1] += 1
    print("matched two-square bonus: " + line(f"{x} vs {y}", v))
