"""Paladini 20.4.1 Wit (release, v25 ordering as source default) equality checks, depth D, N fresh-set positions:
  1. release defaults            == liberty6.exe (20.4.0) with the v25 settings
  2. release liberty_order 0     == liberty6.exe with liberty_order 0 (Fiesta's ordering)
  3. release defaults            == release with the v25 settings sent again
Compares bestmove, score and node count. Usage: python release_check.py [N] [D]
"""
import sys, json, random, subprocess
from pathlib import Path
N = int(sys.argv[1]) if len(sys.argv) > 1 else 40
D = int(sys.argv[2]) if len(sys.argv) > 2 else 7
R = "C:/santorini/worktrees/liberty/build/Paladini_20.4.1_Wit.exe"
LIB = "C:/santorini/worktrees/liberty/build/liberty6.exe"
V25 = json.loads(Path("C:/santorini/worktrees/liberty/tuning/spsa/liberty_v25_t60_grid.json").read_text())["v25"]
rows = [l.split()[0] for l in Path("C:/santorini/worktrees/qsearch-autopsy/lab/fresh/positions.txt").read_text().splitlines() if l.strip()]
random.Random(20).shuffle(rows)
def opts(d): return "".join(f"setoption name {k} value {v}\n" for k, v in d.items())
def search(exe, o, pos):
    out = subprocess.run([exe], input=opts(o) + f"position {pos}\ngo depth {D} score nodes\nquit\n",
                         capture_output=True, text=True).stdout.split()
    return out[out.index("score") + 1], out[out.index("nodes") + 1], out[out.index("bestmove") + 1]
for name, a, b in (("defaults == 20.4.0 v25", (R, {}), (LIB, V25)),
                   ("ordering off == 20.4.0 ordering off", (R, {"liberty_order": 0}), (LIB, {"liberty_order": 0})),
                   ("defaults == defaults + v25 setoptions", (R, {}), (R, V25))):
    bad = sum(search(*a, p) != search(*b, p) for p in rows[:N])
    print(f"{name}: depth {D}, {N} positions, {bad} differ", flush=True)
