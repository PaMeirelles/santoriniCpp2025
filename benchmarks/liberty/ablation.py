"""Liberty ablation at realistic node budgets.

Each of the 600 positions gets the Blitz 60 s p50 node budget for its matchup and phase (floor 50k,
pos600_budget.txt). A reference search (Fiesta, 4x budget) gives the move to compare against. Every
variant reports: how often it plays the reference move (and the base's rate), paired wins/losses on
that against the base, mean completed depth, mean |score - reference score|, and time.

python ablation.py [--report]
"""
import math, os, subprocess, sys
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
EXE = os.path.join(HERE, "probe3.exe")
POS = [l.split() for l in open(os.path.join(HERE, "pos600_budget.txt"))]
WORKERS = int(os.environ.get("LIBERTY_WORKERS", "4"))
OUT = os.path.join(HERE, "results", "budget")

FEATS = dict(hs=425, block=117, dn=295, fh=-33, th=478, nb_h=377, bh=-149, dome=-978, extra=200,
             give_climb=-283, give_win=-416, dome_block=1000, b_near_ally=227, b_near_enemy=-16,
             up_steps=202, enemy_dist=-228)
MFEATS = dict(hs=389, block=110, dn=158, fh=7, th=183, nb_h=230, bh=-90, dome=-508, extra=111,
              give_climb=-196, give_win=-311, dome_block=591, b_near_ally=141, b_near_enemy=8,
              up_steps=121, enemy_dist=-142)


def ws(feats, **over):
    f = dict(feats); f.update(over)
    return "liberty_order=1 " + " ".join(f"liberty_w_{k}={v}" for k, v in f.items())


C = ws(FEATS)
M = ws(MFEATS)
VARIANTS = [
    ("base", "", 1),
    ("ref", "", 4),
    # structure: which part carries the gain
    ("cheap_d2", C + " liberty_order_depth=2", 1),
    ("cheap_d3", C + " liberty_order_depth=3", 1),
    ("cheap_d4", C + " liberty_order_depth=4", 1),
    ("cheap_d5", C + " liberty_order_depth=5", 1),
    ("mw_d2", M + " liberty_order_depth=2", 1),                      # merged weights, climbers first, killers on top
    ("mlist_d2", M + " liberty_merge=1 liberty_order_depth=2", 1),   # + one list, killers still on top
    ("merged_d2", M + " liberty_merge=1 liberty_w_killer=1000 liberty_order_depth=2", 1),  # + killer bonus
    ("merged_d3", M + " liberty_merge=1 liberty_w_killer=1000 liberty_order_depth=3", 1),
    ("merged_d4", M + " liberty_merge=1 liberty_w_killer=1000 liberty_order_depth=4", 1),
]
# one feature off at a time, on cheap from depth 4
for k in FEATS:
    VARIANTS.append((f"cheap_d4_no_{k}", ws(FEATS, **{k: 0}) + " liberty_order_depth=4", 1))
VARIANTS.append(("base2", "", 1))  # timing drift check


def run(name, params, mult):
    out = os.path.join(OUT, f"{name}.txt")
    if os.path.exists(out):
        return
    shards = [[] for _ in range(WORKERS)]
    # largest budgets first, dealt round robin, so shards finish together
    order = sorted(range(len(POS)), key=lambda i: -int(POS[i][0]))
    for j, i in enumerate(order):
        shards[j % WORKERS].append(i)

    def go(shard):
        inp = "".join(f"{int(POS[i][0]) * mult} {POS[i][1]}\n" for i in shard)
        r = subprocess.run([EXE, "budget", "0"] + params.split(), input=inp,
                           capture_output=True, text=True, check=True)
        return list(zip(shard, r.stdout.splitlines()))

    rows = {}
    with ThreadPoolExecutor(WORKERS) as ex:
        for part in ex.map(go, shards):
            rows.update(part)
    os.makedirs(OUT, exist_ok=True)
    with open(out + ".tmp", "w") as f:
        f.write(f"# mult {mult} params {params}\n")
        for i in range(len(POS)):
            f.write(rows[i] + "\n")
    os.replace(out + ".tmp", out)


def load(name):
    rows = []
    for line in open(os.path.join(OUT, f"{name}.txt")):
        if line.startswith("#"):
            continue
        d, sc, n, mv, *_rest, us = line.split()
        rows.append(dict(depth=int(d), score=int(sc), nodes=int(n), move=mv, us=int(us)))
    return rows


def clampsc(s):
    return max(-2000, min(2000, s))


def report(name, base, ref):
    c = load(name)
    n = len(c)
    agree = sum(x["move"] == r["move"] for x, r in zip(c, ref))
    bagree = sum(x["move"] == r["move"] for x, r in zip(base, ref))
    win = sum(x["move"] == r["move"] and b["move"] != r["move"] for x, b, r in zip(c, base, ref))
    loss = sum(x["move"] != r["move"] and b["move"] == r["move"] for x, b, r in zip(c, base, ref))
    err = sum(abs(clampsc(x["score"]) - clampsc(r["score"])) for x, r in zip(c, ref)) / n
    depth = sum(x["depth"] for x in c) / n
    t = sum(x["us"] for x in c) / sum(b["us"] for b in base) - 1
    logs = [math.log(max(x["us"], 1) / max(b["us"], 1)) for x, b in zip(c, base)]
    gt = math.exp(sum(logs) / n) - 1
    same = sum(x["move"] == b["move"] for x, b in zip(c, base))
    return (f"RESULT {name:24s} ref-move {100*agree/n:5.1f}% (base {100*bagree/n:5.1f}%) +{win}/-{loss}  "
            f"depth {depth:5.2f}  |score-ref| {err:5.1f}  time total {100*t:+5.1f}% geo {100*gt:+5.1f}%  "
            f"same move as base {100*same/n:4.1f}%")


def report_all():
    base, ref = load("base"), load("ref")
    for name, _, _ in VARIANTS:
        if name in ("base", "ref") or not os.path.exists(os.path.join(OUT, f"{name}.txt")):
            continue
        print(report(name, base, ref), flush=True)


if __name__ == "__main__":
    if "--report" in sys.argv:
        report_all()
        sys.exit(0)
    total = len(VARIANTS)
    for k, (name, params, mult) in enumerate(VARIANTS):
        run(name, params, mult)
        print(f"PROGRESS {k + 1}/{total}", flush=True)
        if name not in ("base", "ref"):
            print(report(name, load("base"), load("ref")), flush=True)
    print("NOTIFY Liberty ablation done", flush=True)
