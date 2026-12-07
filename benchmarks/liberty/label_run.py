import os, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
HERE = os.path.dirname(os.path.abspath(__file__))
depth, p, out = sys.argv[1], sys.argv[2], sys.argv[3]
pos = [l.split()[-1] for l in open(os.path.join(HERE, "pos600.txt"))]
def go(k):
    shard = pos[k::12]
    env = dict(os.environ, LIBERTY_P=p, LIBERTY_SEED=str(1000 + k))
    r = subprocess.run([os.path.join(HERE, "probe.exe"), "label", depth], input="\n".join(shard) + "\n",
                       capture_output=True, text=True, env=env)
    return r.stderr
with ThreadPoolExecutor(12) as ex, open(out, "w") as f:
    for part in ex.map(go, range(12)):
        f.write(part)
