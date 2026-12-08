"""Winning moves vs killers: in the merged-list variants (mlist/slim/body) killers score 700000-900000 and a winning
move 650000, so killers are searched before an available win at depth>=4 nodes. How often, and how many?"""
import json, numpy as np
from variants import *
LINES = open("C:/santorini/worktrees/liberty/benchmarks/liberty/results/nodes_games_d8.jsonl").read().splitlines()
win = np.zeros(len(node), bool)
cache = {}
for i in range(nn):
    r = json.loads(LINES[N["line"][i]]); ms = r["m"]
    s, e = starts[i], ends[i]
    for j in range(s, e):
        win[j] = bool(ms[order[j]][9])
nw = np.add.reduceat(win.astype(int), starts) > 0
print("nodes with a non-TT winning move:", nw.sum(), "of", nn, f"({100*nw.mean():.1f}%)")
for lab, gm in [("depth>=4", N["d"] >= 4), ("depth<=3", N["d"] <= 3), ("ply 0-1", N["ply"] <= 1)]:
    m = gm & nw
    print(f"\n== {lab}: {m.sum()} win-available nodes ({100*m.sum()/gm.sum():.1f}% of {gm.sum()}); TT-move-cut among them {100*np.mean(N['ttcut'][m]==1):.0f}%")
    for v in ["fiesta", "mw_d4", "mlist_d4", "merged_d4", "slim2_shared", "body12_vac01"]:
        k = keys[v].copy()
        if v not in ("fiesta",):
            k = np.where(win, np.where(killer, k, 0) * 0 + (650000 if v == "merged_d4" else 650000), k) if v == "merged_d4" else k
        # engine: winning -> 650000 (no killer bonus) ; killers on top (1e9) for mlist/slim/body; mw climbers first
        if v == "merged_d4":
            k = np.where(win, 1e8, keys[v])                      # 650000 beats every fitted score + 1000
        elif v in ("mlist_d4", "slim2_shared", "body12_vac01"):
            k = np.where(win, 1e8, keys[v])                      # below killers (1e9), above everything else
        elif v == "mw_d4":
            k = np.where(win, 1e10 + 1e8, keys[v])               # climber list first; win tops climbers (killers are quiets)
        o = np.lexsort((-k, nid)); r = np.empty(len(o), np.int64); r[o] = np.arange(len(o)) - starts[nid[o]]
        before = np.full(nn, 99); np.minimum.at(before, nid[win], r[win])
        b = before[m]
        print(f"  {v:13s} moves searched before the win: mean {b.mean():.2f}  share with >=1: {100*np.mean(b>=1):.0f}%  with >=2: {100*np.mean(b>=2):.0f}%")
