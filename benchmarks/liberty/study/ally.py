"""Build next to the ally split like the enemy terms (ally's square after the move, Hermes second walk included):
ally_climb (build ends one above the ally), ally_level, ally_down, ally_wall (two or more above, or a dome).
Also: build height leave-one-out, and a version without the Atlas/Hephaestus power terms. Deep nodes, wins removed."""
import os, sys, json, time, numpy as np
os.environ["PREP"] = "prep4.npz"
exec(open("fitcmp.py").read().split("TRASH = ")[0])
sys.path.insert(0, "C:/santorini/worktrees/liberty/benchmarks/liberty"); import features as FT
ADJ = FT.ADJ
A = {k: np.zeros(len(node)) for k in ["ally_climb", "ally_level", "ally_down", "ally_wall"]}
for i in range(nn):
    r = json.loads(LINES[N["line"][i]]); ms = r["m"]
    h, own, opp, gd, ogd = FT.parse(r["pos"])
    for j in range(starts[i], ends[i]):
        kind_, score_, fr, to, bsq, ex, dome, fr2, to2, w_ = ms[order[j]][:10]
        no = [to if w == fr else (to2 if (fr2 >= 0 and w == fr2) else w) for w in own]
        al = [w for w in no if w != to][0]
        h2 = h[:]; builds = [bsq] + ([ex] if ex >= 0 and ex != bsq else [])
        for s in builds: h2[s] = 4 if dome else min(4, h2[s] + 1)
        if ex >= 0 and ex == bsq: h2[bsq] = min(4, h[bsq] + 2)
        ha = h2[al]
        for s in builds:
            if not ADJ[al][s]: continue
            a = h2[s]
            if a >= 4 or a >= ha + 2: A["ally_wall"][j] += 1
            elif a == ha + 1: A["ally_climb"][j] += 1
            elif a == ha: A["ally_level"][j] += 1
            else: A["ally_down"][j] += 1
print(f"ally terms in {time.time()-t0:.0f}s; share of moves: " + ", ".join(f"{k} {100*np.mean(v>0):.1f}%" for k, v in A.items()))
col_ = lambda c: A[c] if c in A else column(c)
BASE = ['dn', 'nb_h', 'give_climb', 'give_win', 'dome_block', 'b_near_ally', 'up_steps', 'wall_climb_h0', 'wall_climb_h1',
        'ht_01', 'ht_02', 'ht_10', 'ht_11', 'ht_12', 'ht_20', 'ht_21', 'ht_22', 'power_3', 'power_5', 'power_7', 'power_11',
        'dc', 'give_level', 'give_down', 'op_mob_d', 'own_t_d']
ALLY = list(A)
models = {"26 terms": BASE, "- build height": [c for c in BASE if c != "nb_h"],
          "- build-near-ally + ally split": [c for c in BASE if c != "b_near_ally"] + ALLY,
          "+ ally split (keep build-near-ally)": BASE + ALLY,
          "- Atlas and Hephaestus power": [c for c in BASE if c not in ("power_3", "power_5")]}
FO = folds(); ref = {}
for name, cols in models.items():
    M = np.column_stack([col_(c) for c in cols]); res = {}
    for tgt in ["cut", "lord"]:
        loss = np.full(nn, np.nan); fck = np.full(nn, -1); ws = []
        for f in FO:
            w = fit(S2(cutnodes & ~f, M)) if tgt == "cut" else fit(S2(allnodes & ~f, M, TL), l2=1e-4, maxiter=400)
            ws.append(w)
            te = S2(cutnodes & f, M) if tgt == "cut" else S2(allnodes & f, M, TL)
            loss[te.nodes] = te.node_loss(te.M @ w)
            if tgt == "cut":
                rows = (cutnodes & f)[nid] & keep; fck[te.nodes] = first_cut(te, te.M @ w, killer[rows])
        m = cutnodes if tgt == "cut" else allnodes
        res[tgt] = (np.nanmean(loss[m]), np.mean(fck[cutnodes]) if tgt == "cut" else None, np.mean(ws, 0))
    if not ref: ref = {t: res[t][0] for t in res}
    sd = np.array([col_(c)[allnodes[nid] & keep].std() for c in cols])
    wtxt = ""
    for c in ["nb_h"] + ALLY + ["b_near_ally"]:
        if c in cols:
            j = cols.index(c); wtxt += f" {c} {res['cut'][2][j]*sd[j]:+.3f}/{res['lord'][2][j]*sd[j]*2.45:+.3f}"
    print(f"{name:36s} gain vs 26 terms: cut {1000*(ref['cut']-res['cut'][0]):+6.1f} mnat, Lord target {1000*(ref['lord']-res['lord'][0]):+6.1f} mnat;"
          f" first cutter {res['cut'][1]:.2f} | per-sd weights cut/Lord:{wtxt}", flush=True)
