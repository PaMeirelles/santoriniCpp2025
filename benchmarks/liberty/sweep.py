"""Liberty sweep: fixed-depth search effort on benchmark positions for several setting sets.

python sweep.py DEPTH NAME "k=v k=v" [NAME "k=v ..."]...   (NAME base with "" is the control)
Writes results/d{DEPTH}_{NAME}.txt and prints a comparison against results/d{DEPTH}_base.txt.
"""
import math, os, random, subprocess, sys
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
EXE = os.path.join(HERE, os.environ.get("LIBERTY_EXE", "probe.exe"))
POS = [l.split() for l in open(os.path.join(HERE, "../nullmove/positions.txt"))]
WORKERS = int(os.environ.get("LIBERTY_WORKERS", "12"))


def run(depth, name, params):
    out = os.path.join(HERE, "results", f"d{depth}_{name}.txt")
    if os.path.exists(out):
        return out
    shards = [[] for _ in range(WORKERS)]
    for i, p in enumerate(POS):
        shards[i % WORKERS].append((i, p[-1]))

    def go(shard):
        inp = "\n".join(p for _, p in shard) + "\n"
        r = subprocess.run([EXE, "search", str(depth)] + params.split(), input=inp,
                           capture_output=True, text=True, check=True)
        return list(zip([i for i, _ in shard], r.stdout.splitlines()))

    rows = {}
    with ThreadPoolExecutor(WORKERS) as ex:
        for part in ex.map(go, shards):
            rows.update(part)
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with open(out, "w") as f:
        f.write(f"# params {params}\n")
        for i in range(len(POS)):
            f.write(rows[i] + "\n")
    return out


def load(path):
    rows = []
    for line in open(path):
        if line.startswith("#"):
            continue
        d, sc, n, mv, cuts, osum, first, reo, us = line.split()
        rows.append(dict(depth=int(d), score=int(sc), nodes=int(n), move=mv, cuts=int(cuts),
                         osum=int(osum), first=int(first), us=int(us)))
    return rows


def compare(depth, name):
    base = load(os.path.join(HERE, "results", f"d{depth}_base.txt"))
    cand = load(os.path.join(HERE, "results", f"d{depth}_{name}.txt"))
    pairs = [(b, c) for b, c in zip(base, cand) if b["depth"] == c["depth"] and b["nodes"] > 200]
    logs = [math.log(c["nodes"] / b["nodes"]) for b, c in pairs]
    gm = math.exp(sum(logs) / len(logs)) - 1
    rng = random.Random(1)
    boots = sorted(math.exp(sum(rng.choice(logs) for _ in logs) / len(logs)) - 1 for _ in range(2000))
    tb = sum(b["nodes"] for b, _ in pairs); tc = sum(c["nodes"] for _, c in pairs)
    ttb = sum(b["us"] for b, _ in pairs); ttc = sum(c["us"] for _, c in pairs)
    cuts = sum(c["cuts"] for _, c in pairs); osum = sum(c["osum"] for _, c in pairs)
    first = sum(c["first"] for _, c in pairs)
    same = sum(b["move"] == c["move"] for b, c in pairs)
    fewer = sum(c["nodes"] < b["nodes"] for b, c in pairs)
    more = sum(c["nodes"] > b["nodes"] for b, c in pairs)
    return (f"{name:28s} n={len(pairs)} total {100*(tc/tb-1):+6.2f}%  geo {100*gm:+6.2f}% "
            f"[{100*boots[50]:+.2f},{100*boots[1949]:+.2f}]  fewer/more {fewer}/{more}  "
            f"time {100*(ttc/ttb-1):+6.2f}%  cut ord {osum/cuts:.3f} first {100*first/cuts:.2f}%  same move {same}")


if __name__ == "__main__":
    depth = int(sys.argv[1])
    run(depth, "base", "")
    args = sys.argv[2:]
    names = ["base"]
    for name, params in zip(args[::2], args[1::2]):
        run(depth, name, params)
        names.append(name)
    for name in names:
        print("RESULT " + compare(depth, name), flush=True)
