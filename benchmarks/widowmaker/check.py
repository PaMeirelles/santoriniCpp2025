"""Widowmaker (Wit 20.4.1 + Nice's Athena climb term) equality checks, depth D, N fresh-set positions
with Athena on the board:
  1. widowmaker, climb off        == Paladini_20.4.1_Wit (search: bestmove, score, nodes)
  2. widowmaker, liberty_order 0 + climb 100/50 == nice.exe 100/50 (search)
  3. widowmaker evalq, climb 100/50 == nice.exe evalq 100/50 (all Athena positions)
Usage: python check.py [N] [D]"""
import sys, random, subprocess
from pathlib import Path
N = int(sys.argv[1]) if len(sys.argv) > 1 else 40
D = int(sys.argv[2]) if len(sys.argv) > 2 else 7
W = str(Path(__file__).resolve().parents[2] / "build/widowmaker.exe")
WIT = "C:/Users/rafae/PycharmProjects/santoriniMediator/engines/Paladini/Wit/Paladini_20.4.1_Wit.exe"
NICE = "C:/santorini/worktrees/nice/build/nice.exe"
ON = {"athena_climb_stm": 100, "athena_climb_wait": 50}
rows = [l.split()[0] for l in Path("C:/santorini/worktrees/qsearch-autopsy/lab/fresh/positions.txt").read_text().splitlines() if l.strip()]
rows = [p for p in rows if "2" in p[51:53]]
def opts(d): return "".join(f"setoption name {k} value {v}\n" for k, v in d.items())
def search(exe, o, pos):
    out = subprocess.run([exe], input=opts(o) + f"position {pos}\ngo depth {D} score nodes\nquit\n",
                         capture_output=True, text=True).stdout.split()
    return out[out.index("score") + 1], out[out.index("nodes") + 1], out[out.index("bestmove") + 1]
def evalq(exe, o):
    inp = opts(o) + "".join(f"position {p}\nevalq\n" for p in rows) + "quit\n"
    return [l for l in subprocess.run([exe], input=inp, capture_output=True, text=True).stdout.splitlines()
            if l.startswith("info static")]
sample = random.Random(22).sample(rows, N)
for name, a, b in (("climb off == Wit 20.4.1", (W, {"athena_climb": 0}), (WIT, {})),
                   ("ordering off + 100/50 == nice 100/50", (W, {"liberty_order": 0, **ON}), (NICE, ON))):
    bad = sum(search(*a, p) != search(*b, p) for p in sample)
    print(f"{name}: depth {D}, {N} Athena positions, {bad} differ", flush=True)
a, b = evalq(W, ON), evalq(NICE, ON)
print(f"evalq 100/50 == nice: {len(rows)} Athena positions, {sum(x != y for x, y in zip(a, b)) + abs(len(a) - len(b))} differ")
