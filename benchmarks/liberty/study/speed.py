"""Cost of the new terms: same search tree (tiny weights never change the rounded score), time difference only."""
import os, subprocess, sys, time
os.environ["PATH"] = r"C:\msys64\mingw64\bin;" + os.environ["PATH"]
LIB = "C:/santorini/worktrees/liberty/benchmarks/liberty"
depth, gate, reps = sys.argv[1], sys.argv[2], int(sys.argv[3])
base = open(f"{LIB}/slim2_opts.txt").read().split()
base = [o for o in base if not o.startswith("liberty_order_depth")] + [f"liberty_order_depth={gate}"]
pos = [l.split()[-1] for l in open(f"{LIB}/../nullmove/positions.txt")][::6]
inp = "\n".join(pos) + "\n"
T = 1e-6
V = {"slim2_shared": [], "+fix_swap": ["liberty_fix_swap=1"], "+give_level/down": [f"liberty_w_give_level={T}", f"liberty_w_give_down={T}"],
     "+enemy mobility": [f"liberty_w_op_mob={T}"], "+own mobility": [f"liberty_w_my_mob={T}"], "+own threats": [f"liberty_w_own_t={T}"],
     "+all": ["liberty_fix_swap=1"] + [f"liberty_w_{t}={T}" for t in ["give_level", "give_down", "op_mob", "my_mob", "own_t"]]}
best = {k: None for k in V}; nodes = {}
for r in range(reps):
    for k, extra in V.items():
        out = subprocess.run([f"{LIB}/probe7.exe", "search", depth] + base + extra, input=inp, capture_output=True, text=True, check=True).stdout.splitlines()
        us = sum(int(l.split()[-1]) for l in out); n = sum(int(l.split()[2]) for l in out)
        nodes.setdefault(k, n)
        best[k] = us if best[k] is None else min(best[k], us)
b = best["slim2_shared"]
for k in V:
    print(f"gate {gate} depth {depth}: {k:18s} nodes {nodes[k]:>11,d} {'(same tree)' if nodes[k]==nodes['slim2_shared'] else '(TREE DIFFERS)'}  "
          f"time {best[k]/1e6:7.2f}s  {100*(best[k]/b-1):+5.1f}%")
