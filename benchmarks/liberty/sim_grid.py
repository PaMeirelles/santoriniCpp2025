import sys, json, itertools
sys.argv = [sys.argv[0], sys.argv[1]]
exec(open("analyze_labels.py").read().split("# --- premise")[0])
rows = [json.loads(l) for l in open(sys.argv[1])]
bs = [simulate(r, {}) for r in rows]
idx = [i for i, b in enumerate(bs) if b is not None and b > 1]
mb = sum(bs[i] for i in idx) / len(idx)
print(f"base {mb:.2f} over {len(idx)}")
grid = [dict(ft=ft, build=b, **({"from": fr})) for ft in (0, -200, -800) for b in (0, 100, 200, 400) for fr in (0, 200, 400)]
for w in grid:
    if not any(w.values()): continue
    xs = [simulate(rows[i], w) for i in idx]
    better = sum(x < bs[i] for x, i in zip(xs, idx)); worse = sum(x > bs[i] for x, i in zip(xs, idx))
    print(f"{w}  mean {sum(xs)/len(xs):6.2f}  better {better} worse {worse}", flush=True)
