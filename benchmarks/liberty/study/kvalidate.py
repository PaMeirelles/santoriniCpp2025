"""Check the Python Knight encoder against the Davi visits exe (Knight weights): decision priors along
one move per node, for nodes of every mover god."""
import sys, json, numpy as np
sys.path.insert(0, "C:/Users/rafae/CLionProjects/santorini-davi-visits/tuning")
from davi_visits import Engine
import knight as K

LINES = open("C:/santorini/worktrees/liberty/benchmarks/liberty/results/nodes_games_d8.jsonl").read().splitlines()
eng = Engine(exe=r"C:\Users\rafae\AppData\Local\Temp\claude\s\272711933266\scratchpad\knight\Davi_visits.exe")
rng = np.random.default_rng(3)
by_god = {}
for i in rng.permutation(len(LINES))[:3000]:
    r = json.loads(LINES[i]); p = r["pos"]
    g = K.GODS[p[51]] if p[50] == "0" else K.GODS[p[52]]
    by_god.setdefault(g, []).append(r)
worst = 0
for g in sorted(by_god):
    for r in by_god[g][:3]:
        moves = [tuple(m[2:10]) for m in r["m"]]
        B = K.Batch(); out = K.node_states(r["pos"], moves, B, with_value=False)
        P, V = B.eval()
        legal = {}
        for paths, _ in out:
            for steps in paths:
                for s, a, key in steps: legal.setdefault(s, set()).add(a)
        # pick a non-winning move with the most decision steps
        j = max(range(len(out)), key=lambda k: (len(out[k][0][-1]), len(out[k][0]), -moves[k][7]))
        steps = out[j][0][-1]; acts = []
        for s, a, key in steps:
            eng.newgame(); eng.position(r["pos"], acts)
            o = eng.go(maxvisits=1, visits=True)
            d = o.decisions[0]
            exe = {c.action: c.prior for c in d.children}
            L = sorted(legal[s]); z = P[s, L].sum()
            mine = {a_: P[s, a_] / z for a_ in L}
            extra_exe = set(exe) - set(mine); extra_mine = set(mine) - set(exe)
            common = set(exe) & set(mine)
            if extra_exe or extra_mine:   # compare on the common set, renormalised
                ze = sum(exe[a_] for a_ in common); zm = sum(mine[a_] for a_ in common)
                dif = max(abs(exe[a_] / ze - mine[a_] / zm) for a_ in common) if common else -1
            else:
                dif = max(abs(exe[a_] - mine[a_]) for a_ in common)
            worst = max(worst, dif)
            print(f"god {g:2d} phase {d.phase} step-key {key[0]:3s} n_exe {len(exe):3d} n_mine {len(mine):3d} "
                  f"only-exe {len(extra_exe)} only-mine {len(extra_mine)} max|dp| {dif:.4f}  value exe {d.q:+.3f} mine {V[s]:+.3f}")
            acts.append(a)
print("worst", worst)
eng.close()
