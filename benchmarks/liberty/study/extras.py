"""Extras. A: killers vs the LMR-protected slots. B: wins searched after killers (TT not cutting).
C: per-god refits (sign flips, specialisation gain). D: swap/push moves with the enemy's real square."""
import json, sys, time, numpy as np
from variants import *
sys.path.insert(0, "C:/santorini/worktrees/liberty/benchmarks/liberty")
import features as FT
t0 = time.time()
LINES = open("C:/santorini/worktrees/liberty/benchmarks/liberty/results/nodes_games_d8.jsonl").read().splitlines()
win = np.zeros(len(node), bool)
sp = F("swap_push") > 0
fixcols = {k: np.array(column(k), dtype=np.float64) for k in
           ["give_climb", "give_win", "dome_block", "wall_climb_h0", "wall_climb_h1", "up_steps", "b_near_enemy", "dc"]}
ADJ, NB = FT.ADJ, FT.NB
for i in range(nn):
    r = json.loads(LINES[N["line"][i]]); ms = r["m"]
    s, e = starts[i], ends[i]
    rows_sp = [j for j in range(s, e) if sp[j]]
    for j in range(s, e):
        win[j] = bool(ms[order[j]][9])
    if not rows_sp: continue
    h, own, opp, gd, ogd = FT.parse(r["pos"])
    for j in rows_sp:
        kind_, score_, fr, to, bsq, ex, dome, fr2, to2, w_ = ms[order[j]][:10]
        new_opp = list(opp); k = opp.index(to)
        new_opp[k] = fr if gd in (0, 10) else (to + (to - fr) if gd == 7 else to)
        new_own = [to if w == fr else w for w in own]
        h2 = h[:]; builds = [bsq] + ([ex] if ex >= 0 and ex != bsq else [])
        for b_ in builds: h2[b_] = 4 if dome else min(4, h2[b_] + 1)
        if ex >= 0 and ex == bsq: h2[bsq] = min(4, h[bsq] + 2)
        nb_h = h2[bsq]; th = h[to]; occ = set(new_own) | set(new_opp)
        fixcols["give_climb"][j] = sum(1 for e_ in new_opp if ADJ[e_][bsq] and nb_h < 4 and nb_h - h[e_] == 1)
        fixcols["give_win"][j] = sum(1 for e_ in new_opp for b_ in builds if ADJ[e_][b_] and h[e_] == 2 and h2[b_] == 3)
        fixcols["dome_block"][j] = sum(1 for e_ in new_opp for b_ in builds if ADJ[e_][b_] and h[e_] == 2 and h[b_] == 3 and h2[b_] == 4)
        fixcols["wall_climb_h0"][j] = sum(1 for e_ in new_opp for b_ in builds if ADJ[e_][b_] and h[e_] == 0 and h[b_] == 1 and h2[b_] >= 2)
        fixcols["wall_climb_h1"][j] = sum(1 for e_ in new_opp for b_ in builds if ADJ[e_][b_] and h[e_] == 1 and h[b_] == 2 and h2[b_] >= 3)
        fixcols["up_steps"][j] = sum(1 for q in NB[to] if q not in occ and h2[q] - th == 1 and h2[q] < 4)
        fixcols["b_near_enemy"][j] = sum(1 for e_ in new_opp if ADJ[e_][bsq])
        ed = min(max(abs(to % 5 - e_ % 5), abs(to // 5 - e_ // 5)) for e_ in new_opp)
        fixcols["dc"][j] = ed - F("enemy_dist_before")[j] if False else ed - X[j, col["enemy_dist_before"]]
print(f"parsed in {time.time()-t0:.0f}s; swap/push rows {sp.sum()} by mover god {np.bincount(god[sp], minlength=12).tolist()}")
for k, v in fixcols.items():
    ch = (v != column(k)) & sp
    print(f"  {k:14s} changed on {ch.sum():6d} of {sp.sum()} swap/push rows; mean stale {column(k)[sp].mean():+.3f} fixed {v[sp].mean():+.3f}")

print("\nA. killers and the LMR-protected slots (first two non-TT moves), depth>=4 nodes")
nk = np.add.reduceat(killer.astype(int), starts)
for lab, gm in [("cut-relevant d>=4", cut_rel & (N["d"] >= 4)), ("all d>=4", N["d"] >= 4), ("ply 0-1", N["ply"] <= 1)]:
    print(f"  {lab}: legal killers per node: " + ", ".join(f"{c}: {100*np.mean(nk[gm]==c):.0f}%" for c in range(4)))
    for v in ["mlist_d4", "slim2_shared", "merged_d4"]:
        sc = keys[v] - (1e9 * killer if v != "merged_d4" else 1000 * killer)    # fitted score without the killer lift
        o = np.lexsort((-sc, nid)); top = np.zeros(len(node), bool); top[o[np.r_[True, nid[o][1:] != nid[o][:-1]]]] = True
        o2 = np.lexsort((-keys[v], nid)); rk = np.empty(len(o2), np.int64); rk[o2] = np.arange(len(o2)) - starts[nid[o2]]
        slot = np.zeros(nn); np.add.at(slot, nid[top], rk[top])
        print(f"    {v:13s} fitted favourite lands in a protected slot {100*np.mean(slot[gm] < 2):.0f}% of nodes; first slot {100*np.mean(slot[gm] < 1):.0f}%")

print("\nB. win available, TT move not cutting")
nw = np.add.reduceat(win.astype(int), starts) > 0
for lab, gm in [("depth>=4", N["d"] >= 4), ("depth<=3", N["d"] <= 3)]:
    m = gm & nw & (N["ttcut"] != 1)
    for v in ["fiesta", "mlist_d4", "slim2_shared", "merged_d4"]:
        kk = keys[v] if v == "fiesta" else np.where(win, 1e8, keys[v])
        o = np.lexsort((-kk, nid)); rk = np.empty(len(o), np.int64); rk[o] = np.arange(len(o)) - starts[nid[o]]
        b = np.full(nn, 99); np.minimum.at(b, nid[win], rk[win])
        print(f"  {lab}: {m.sum()} nodes ({100*m.sum()/gm.sum():.2f}% of nodes)  {v:13s} moves before the win: mean {b[m].mean():.2f}, >=1 in {100*np.mean(b[m]>=1):.0f}%")

test = (N["root"] % 5) == 0
print("\nC. per mover god: slim2_shared refitted on that god only (cut labels, train roots), held-out loss vs pooled weights")
Mb = design(SLIM2_SHARED)
wp = fit(Sub(cut_rel & ~test, Mb))
show = ["block", "dn", "nb_h", "give_climb", "give_win", "dome_block", "b_near_ally", "up_steps", "wall_climb_h0", "wall_climb_h1", "dc"]
print(f"{'god':11s} {'n_test':>6s} {'pooled':>7s} {'own':>7s} {'gain':>6s} | " + " ".join(f"{c[:9]:>9s}" for c in show))
print(f"{'pooled':11s} {'':6s} {'':7s} {'':7s} {'':6s} | " + " ".join(f"{wp[SLIM2_SHARED.index(c)]:+9.2f}" for c in show))
for gi, gname in enumerate(GN):
    gm = N["mover"] == gi
    if (cut_rel & gm & test).sum() < 40: continue
    wg = fit(Sub(cut_rel & gm & ~test, Mb), l2=1e-2)
    te = Sub(cut_rel & gm & test, Mb)
    lp_, lg_ = te.node_loss(te.M @ wp).mean(), te.node_loss(te.M @ wg).mean()
    flag = lambda c: "*" if np.sign(wg[SLIM2_SHARED.index(c)]) != np.sign(wp[SLIM2_SHARED.index(c)]) and abs(wg[SLIM2_SHARED.index(c)]) > 0.2 else " "
    print(f"{gname:11s} {te.n:6d} {lp_:7.3f} {lg_:7.3f} {1000*(lp_-lg_):+6.0f} | " + " ".join(f"{wg[SLIM2_SHARED.index(c)]:+8.2f}{flag(c)}" for c in show), flush=True)

print("\nD. swap/push moves scored with the enemy's real square (5-fold CV, cut-relevant nodes)")
FO = folds()
def cv(M):
    loss = np.full(nn, np.nan)
    for f in FO:
        w = fit(Sub(cut_rel & ~f, M)); te = Sub(cut_rel & f, M); loss[te.nodes] = te.node_loss(te.M @ w)
    return loss, w
Mf = np.column_stack([fixcols[c] if c in fixcols else column(c) for c in SLIM2_SHARED])
l0, w0 = cv(Mb); l1, w1 = cv(Mf)
for lab, gm in [("all", np.ones(nn, bool)), ("mover Apollo/OldApollo", np.isin(N["mover"], [0, 10])), ("mover Minotaur", N["mover"] == 7)]:
    m = cut_rel & gm
    print(f"  {lab:24s} n={m.sum():5d}  stale {np.nanmean(l0[m]):.4f}  fixed {np.nanmean(l1[m]):.4f}  gain {1000*(np.nanmean(l0[m])-np.nanmean(l1[m])):+.1f} mnat")
print("  weights stale -> fixed: " + ", ".join(f"{c} {w0[SLIM2_SHARED.index(c)]:+.2f}->{w1[SLIM2_SHARED.index(c)]:+.2f}" for c in ["give_climb", "dc", "up_steps", "power_0", "power_7", "power_10"] if c in SLIM2_SHARED))
print(f"done {time.time()-t0:.0f}s")
