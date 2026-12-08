"""Premise test and node-local policy simulation on oracle-labelled cutoff nodes."""
import json, sys
from collections import defaultdict

rows = [json.loads(l) for l in open(sys.argv[1])]
FEATS = ["ft", "to", "from", "build", "to+build"]

def builds(m):
    return {m[5]} | ({m[6]} if m[6] >= 0 else set())

def base_order(ms):
    tt = [m for m in ms if m[0] == 0]
    cl = [m for m in ms if m[0] == 1]
    q = [m for m in ms if m[0] == 2]
    # climbers: pick_move = selection with swap (first max wins)
    cl = cl[:]
    for i in range(len(cl)):
        b = max(range(i, len(cl)), key=lambda j: (cl[j][1], -j))
        cl[i], cl[b] = cl[b], cl[i]
    return tt, cl, q

class Mem:
    def __init__(s):
        s.ft = defaultdict(int); s.to = defaultdict(int); s.fr = defaultdict(int); s.b = defaultdict(int); s.tb = defaultdict(int)
    def rec(s, m):
        s.ft[(m[2], m[4])] += 1; s.to[m[4]] += 1; s.fr[m[2]] += 1
        for b in builds(m): s.b[b] += 1
        for b in builds(m): s.tb[(m[4], b)] += 1
    def feats(s, m):
        return [s.ft[(m[2], m[4])] > 0, s.to[m[4]] > 0, s.fr[m[2]] > 0,
                any(s.b[b] > 0 for b in builds(m)), any(s.tb[(m[4], b)] > 0 for b in builds(m))]
    def pen(s, m, w):
        return (w.get("ft", 0) * s.ft[(m[2], m[4])] + w.get("to", 0) * s.to[m[4]] + w.get("from", 0) * s.fr[m[2]]
                + w.get("build", 0) * max(s.b[b] for b in builds(m)))

def simulate(r, w, independent=False, climbers=True):
    """Index (1-based) of the first labelled cutter under the policy; None if no cutter."""
    tt, cl, q = base_order(r["m"])
    mem = Mem(); n = 0
    seq_lists = [(tt, False), (cl[:], False), (q[:], True)]
    for lst, stable in seq_lists:
        lst = lst[:]
        for i in range(len(lst)):
            if w and (stable or climbers) and (mem.ft or mem.to):
                b = max(range(i, len(lst)), key=lambda j: (lst[j][1] - mem.pen(lst[j], w), -j))
                if stable:
                    lst.insert(i, lst.pop(b))
                else:
                    lst[i], lst[b] = lst[b], lst[i]
            m = lst[i]; n += 1
            if m[7]: return n
            mem.rec(m)
    return None

# --- premise: at the baseline first-failure point(s), cutter rate among remaining by feature
share = [[0, 0] for _ in FEATS]; hit = [[0, 0] for _ in FEATS]
node_lift = [[] for _ in FEATS]
first_idx = []
nodes_with_cutter = 0
for r in rows:
    tt, cl, q = base_order(r["m"])
    seq = tt + cl + q
    k = next((i for i, m in enumerate(seq) if m[7]), None)
    if k is None: continue
    nodes_with_cutter += 1
    first_idx.append(k + 1)
    if k == 0: continue
    mem = Mem()
    for m in seq[:k]: mem.rec(m)
    rest = seq[k:]
    for fi in range(len(FEATS)):
        c = [[0, 0], [0, 0]]
        for m in rest:
            sh = mem.feats(m)[fi]
            share[fi][sh] += 1; hit[fi][sh] += m[7]
            c[sh][0] += 1; c[sh][1] += m[7]
        if c[0][0] and c[1][0]:
            node_lift[fi].append((c[1][1] / c[1][0], c[0][1] / c[0][0]))

print(f"nodes {len(rows)}, with a labelled cutter {nodes_with_cutter}; "
      f"baseline first cutter at 1: {sum(i == 1 for i in first_idx)}, mean index {sum(first_idx)/len(first_idx):.2f}")
by_d = defaultdict(list)
for r in rows: by_d[r["d"]].append(r)
print("depth counts", {d: len(v) for d, v in sorted(by_d.items())})
print("\nPremise (moves after the baseline failures, before the first cutter is reached):")
for fi, f in enumerate(FEATS):
    p1 = hit[fi][1] / max(1, share[fi][1]); p0 = hit[fi][0] / max(1, share[fi][0])
    nl = node_lift[fi]
    a1 = sum(x for x, _ in nl) / len(nl); a0 = sum(y for _, y in nl) / len(nl)
    print(f"  {f:9s} cutter rate sharing {100*p1:5.1f}% (n={share[fi][1]})  not sharing {100*p0:5.1f}% (n={share[fi][0]})"
          f"   node-avg {100*a1:5.1f}% vs {100*a0:5.1f}% over {len(nl)} nodes")

print("\nPolicy simulation (mean index of first cutter, nodes where baseline first move fails):")
pol = {
    "base": ({}, False), "ft400": ({"ft": 400}, False), "ft800": ({"ft": 800}, False), "ft1600": ({"ft": 1600}, False),
    "ft5000": ({"ft": 5000}, False), "to800": ({"to": 800}, False), "to5000": ({"to": 5000}, False),
    "from400": ({"from": 400}, False), "build200": ({"build": 200}, False), "build800": ({"build": 800}, False),
    "ft800+b200": ({"ft": 800, "build": 200}, False),
    "ft1600 indep": ({"ft": 1600}, True),
}
for name, (w, ind) in pol.items():
    xs = [simulate(r, w, ind) for r in rows]
    bs = [simulate(r, {}) for r in rows]
    pairs = [(b, x) for b, x in zip(bs, xs) if b is not None and b > 1]
    mb = sum(b for b, _ in pairs) / len(pairs); mx = sum(x for _, x in pairs) / len(pairs)
    better = sum(x < b for b, x in pairs); worse = sum(x > b for b, x in pairs)
    print(f"  {name:14s} mean {mx:6.2f} (base {mb:.2f})  better {better} worse {worse}")
