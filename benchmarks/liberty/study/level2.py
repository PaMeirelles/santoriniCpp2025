"""Build next to an enemy, split by result height vs the enemy: climb (h+1, give_climb), level (h), down (below h),
wall (h+2 or more / dome). Own and enemy mobility deltas (enemy's real square after swap/push) vs centrality."""
import time, numpy as np
exec(open("extras.py").read().split('print(f"parsed in')[0])
t0 = time.time()
gl = np.zeros(len(node)); gd_ = np.zeros(len(node)); mym = np.zeros(len(node)); opm = np.zeros(len(node))
def mob(h, w, occ): return sum(1 for s in NB[w] if h[s] < 4 and h[s] - h[w] <= 1 and s not in occ)
for i in range(nn):
    r = json.loads(LINES[N["line"][i]]); ms = r["m"]
    h, own, opp, gd, ogd = FT.parse(r["pos"])
    occ0 = set(own) | set(opp)
    m0 = sum(mob(h, w, occ0) for w in own); o0 = sum(mob(h, e, occ0) for e in opp)
    for j in range(starts[i], ends[i]):
        kind_, score_, fr, to, bsq, ex, dome, fr2, to2, w_ = ms[order[j]][:10]
        eo = list(opp)
        if to in opp:
            k = opp.index(to); eo[k] = fr if gd in (0, 10) else (to + (to - fr) if gd == 7 else to)
        no = [to if w == fr else w for w in own]
        if fr2 >= 0: no = [to2 if w == fr2 else w for w in no]
        h2 = h[:]; builds = [bsq] + ([ex] if ex >= 0 and ex != bsq else [])
        for s in builds: h2[s] = 4 if dome else min(4, h2[s] + 1)
        if ex >= 0 and ex == bsq: h2[bsq] = min(4, h[bsq] + 2)
        for s in builds:
            if h2[s] < 4:
                gl[j] += sum(1 for e in eo if ADJ[e][s] and h2[s] == h[e])
                gd_[j] += sum(1 for e in eo if ADJ[e][s] and h2[s] < h[e])
        occ1 = set(no) | set(eo)
        mym[j] = sum(mob(h2, w, occ1) for w in no) - m0
        opm[j] = sum(mob(h2, e, occ1) for e in eo) - o0
print(f"computed in {time.time()-t0:.0f}s; give_down rows {100*np.mean(gd_>0):.1f}%")
fixcols.update(give_level=gl, give_down=gd_, my_mob=mym, op_mob=opm)
def colf(c): return fixcols[c] if c in fixcols else column(c)
B = SLIM2_SHARED
noDn = [c for c in B if c != "dn"]
models = {"base (swap/push fixed)": B, "+ build-near-enemy": B + ["b_near_enemy"], "+ give-level": B + ["give_level"],
          "+ give-level + give-down": B + ["give_level", "give_down"],
          "+ give-level + give-down + build-near-enemy": B + ["give_level", "give_down", "b_near_enemy"],
          "- centrality": noDn, "+ own mobility": B + ["my_mob"], "+ own + enemy mobility": B + ["my_mob", "op_mob"],
          "own + enemy mobility, no centrality": noDn + ["my_mob", "op_mob"],
          "own mobility, no centrality": noDn + ["my_mob"]}
FO = folds(); ref = None
for name, cols in models.items():
    M = np.column_stack([colf(c) for c in cols]); loss = np.full(nn, np.nan); ws = []
    for f in FO:
        w = fit(Sub(cut_rel & ~f, M)); te = Sub(cut_rel & f, M); loss[te.nodes] = te.node_loss(te.M @ w); ws.append(w)
    if ref is None: ref = loss
    wl = np.mean(ws, 0)
    extra = ", ".join(f"{c} {wl[cols.index(c)]:+.2f}" for c in ["give_climb", "give_level", "give_down", "b_near_enemy", "my_mob", "op_mob", "dn"] if c in cols)
    msg = " | ".join(f"{lab} {1000*(np.nanmean(ref[m]) - np.nanmean(loss[m])):+6.1f}" for lab, m in
                     [("all", cut_rel), ("d>=4", cut_rel & (N["d"] >= 4)), ("ply<=1", cut_rel & (N["ply"] <= 1)), ("early", cut_rel & (N["blocks"] <= 10))])
    print(f"{name:44s} {msg}   w: {extra}", flush=True)
