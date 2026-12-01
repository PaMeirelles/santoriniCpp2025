"""Per position: fresh engine, go maxnodes N; record move, score, depth, total nodes, aspiration flips."""
import json, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
exe, nodes, out = sys.argv[1], int(sys.argv[2]), sys.argv[3]
extra = "instab" if len(sys.argv) < 5 else ""
rows = [l.split() for l in open(sys.argv[5] if len(sys.argv) > 5 else "positions.txt")]

def run(r):
    g0, g1, ply, pos = r
    cmd = f"position {pos}\ngo maxnodes {nodes} score totalnodes searchdepth {extra}\nquit\n"
    o = subprocess.run([exe], input=cmd, capture_output=True, text=True, timeout=600).stdout
    d = {"gods": [int(g0), int(g1)], "ply": int(ply), "pos": pos}
    for line in o.splitlines():
        t = line.split()
        if line.startswith("bestmove"): d["move"] = t[1]
        elif line.startswith("info score"): d["score"] = int(t[2])
        elif line.startswith("info totalnodes"): d["total"] = int(t[2])
        elif line.startswith("info searchdepth"): d["depth"] = int(t[2])
        elif line.startswith("info aspflips"): d["flips"], d["retries"] = int(t[2]), int(t[4])
    return d

with ThreadPoolExecutor(3) as ex, open(out, "w") as f:
    for d in ex.map(run, rows):
        f.write(json.dumps(d) + "\n")
