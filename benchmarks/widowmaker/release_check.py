"""Paladini 21.0.0 Widowmaker release (50 per climb square as source default) equality checks, depth D,
N fresh-set positions with Athena on the board (search: bestmove, score, nodes):
  1. release defaults     == widowmaker.exe (study build) with athena_climb_stm 50 / _wait 50
  2. release athena_climb 0 == Paladini_20.4.1_Wit
Usage: python release_check.py [N] [D]"""
import sys, random, subprocess
from pathlib import Path
N = int(sys.argv[1]) if len(sys.argv) > 1 else 40
D = int(sys.argv[2]) if len(sys.argv) > 2 else 7
B = Path(__file__).resolve().parents[2] / "build"
R, S = str(B / "Paladini_21.0.0_Widowmaker.exe"), str(B / "widowmaker.exe")
WIT = "C:/Users/rafae/PycharmProjects/santoriniMediator/engines/Paladini/Wit/Paladini_20.4.1_Wit.exe"
rows = [l.split()[0] for l in Path("C:/santorini/worktrees/qsearch-autopsy/lab/fresh/positions.txt").read_text().splitlines() if l.strip()]
rows = random.Random(21).sample([p for p in rows if "2" in p[51:53]], N)
def opts(d): return "".join(f"setoption name {k} value {v}\n" for k, v in d.items())
def search(exe, o, pos):
    out = subprocess.run([exe], input=opts(o) + f"position {pos}\ngo depth {D} score nodes\nquit\n",
                         capture_output=True, text=True).stdout.split()
    return out[out.index("score") + 1], out[out.index("nodes") + 1], out[out.index("bestmove") + 1]
for name, a, b in (("defaults == study 50/50", (R, {}), (S, {"athena_climb_stm": 50, "athena_climb_wait": 50})),
                   ("athena_climb 0 == Wit 20.4.1", (R, {"athena_climb": 0}), (WIT, {}))):
    bad = sum(search(*a, p) != search(*b, p) for p in rows)
    print(f"{name}: depth {D}, {N} Athena positions, {bad} differ", flush=True)
