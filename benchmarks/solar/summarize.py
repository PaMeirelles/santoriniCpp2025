"""Summarize replay_speed.py output: total nodes to reach the same depth, Solar versus Dusk."""

import json
import math
import sys
from pathlib import Path

out = Path(sys.argv[1])
# Per-turn stream, grouped by game; works on a partial run too.
_by_game = {}
for l in (out / "depth-turns.jsonl").open():
    r = json.loads(l)
    _by_game.setdefault(r["game"], []).append(r)
games = [{"game": g, "turns": sorted(ts, key=lambda t: t["ply"])} for g, ts in _by_game.items()]


def geo(xs):
    return math.exp(sum(map(math.log, xs)) / len(xs))


def pct(xs, p):
    s = sorted(xs)
    return s[min(len(s) - 1, int(p * (len(s) - 1)))]


rows = [t for g in games for t in g["turns"]]
ratio = [max(1, t["solar"]["total"]) / max(1, t["dusk"]["total"]) for t in rows]
dusk = sum(t["dusk"]["total"] for t in rows)
solar = sum(t["solar"]["total"] for t in rows)
print(f"{len(games)} games, {len(rows)} turns")
print(f"Total nodes: Dusk {dusk:,}  Solar {solar:,}  Solar/Dusk {solar / dusk:.3f}")
print(f"Per-turn Solar/Dusk: geometric mean {geo(ratio):.3f}, median {pct(ratio, .5):.3f}, "
      f"p10 {pct(ratio, .1):.3f}, p90 {pct(ratio, .9):.3f}")
print(f"Turns Solar used fewer / more / equal nodes: {sum(r < 1 for r in ratio)} / "
      f"{sum(r > 1 for r in ratio)} / {sum(r == 1 for r in ratio)}")
same_move = sum(t["solar"]["move"] == t["dusk"]["move"] for t in rows)
same_score = sum(t["solar"]["score"] == t["dusk"]["score"] for t in rows)
print(f"Same move {same_move}/{len(rows)}, same score {same_score}/{len(rows)}")

print("\nBy own move number (each side's nth search; n=1 has an empty table in both engines)")
print("own move | turns | Dusk nodes | Solar nodes | Solar/Dusk")
buckets = [(1, 1), (2, 2), (3, 5), (6, 10), (11, 15), (16, 99)]
for lo, hi in buckets:
    sel = [t for t in rows if lo <= (t["ply"] + 1) // 2 <= hi]
    if sel:
        d = sum(t["dusk"]["total"] for t in sel)
        s = sum(t["solar"]["total"] for t in sel)
        label = f"{lo}" if lo == hi else f"{lo}-{hi}"
        print(f"{label:>8} | {len(sel):5} | {d:12,} | {s:12,} | {s / d:.3f}")

print("\nPer game")
for g in games:
    d = sum(t["dusk"]["total"] for t in g["turns"])
    s = sum(t["solar"]["total"] for t in g["turns"])
    print(f"match {g['game']}: {len(g['turns'])} turns, Dusk {d:,}, Solar {s:,}, ratio {s / d:.3f}")

par = out / "parity.json"
if par.exists():
    rows = json.loads(par.read_text())
    ref = "dusk_archived"
    for e in rows[0]:
        if e in ("position", ref):
            continue
        same = sum(all(r[e][k] == r[ref][k] for k in ("move", "score", "nodes")) for r in rows)
        print(f"\nParity depth 6 vs archived Dusk 13.0.0: {e} identical move/score/nodes on {same}/{len(rows)}")
