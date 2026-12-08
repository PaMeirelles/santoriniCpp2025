import os, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
HERE = os.path.dirname(os.path.abspath(__file__))
depth, p, out, workers = sys.argv[1], sys.argv[2], sys.argv[3], int(sys.argv[4])
pos = [l.split()[-1] for l in open(os.path.join(HERE, os.environ.get("LIBERTY_POS", "pos600.txt")))]
def go(k):
    idx = list(range(k, len(pos), workers))
    parts = []
    for i in idx:  # one process call per position so root ids are global
        env = dict(os.environ, LIBERTY_P=p, LIBERTY_SEED=str(7000 + i), LIBERTY_ROOT0=str(i))
        r = subprocess.run([os.path.join(HERE, os.environ.get("LIBERTY_EXE", "probe.exe")), "nodes", depth], input=pos[i] + "\n",
                           capture_output=True, text=True, env=env)
        parts.append(r.stderr)
    return "".join(parts)
with ThreadPoolExecutor(workers) as ex, open(out, "w") as f:
    for part in ex.map(go, range(workers)):
        f.write(part)
