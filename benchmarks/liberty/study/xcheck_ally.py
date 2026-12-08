"""Engine terms (probe7 'scores' mode, one weight at a time = 1000) against the Python definitions."""
import json, os, subprocess, sys, random
os.environ["PATH"] = r"C:\msys64\mingw64\bin;" + os.environ["PATH"]
LIB = "C:/santorini/worktrees/liberty/benchmarks/liberty"
sys.path.insert(0, LIB); import features as FT
ADJ, NB = FT.ADJ, FT.NB
lines = open(f"{LIB}/results/nodes_games_d8.jsonl").read().splitlines()
random.seed(4); pos = list(dict.fromkeys(json.loads(lines[i])["pos"] for i in random.sample(range(len(lines)), 400)))
def ref(p, fr, to, bsq, ex, dome, fr2, to2):
    h, own, opp, gd, ogd = FT.parse(p)
    eo = list(opp)
    if to in opp:
        k = opp.index(to); eo[k] = fr if gd in (0, 10) else (to + (to - fr) if gd == 7 else to)
    no = [to if w == fr else (to2 if (fr2 >= 0 and w == fr2) else w) for w in own]
    ally = [w for w in no if w != to][0]
    h2 = h[:]; builds = [bsq] + ([ex] if ex >= 0 and ex != bsq else [])
    for s in builds: h2[s] = 4 if dome else min(4, h2[s] + 1)
    if ex >= 0 and ex == bsq: h2[bsq] = min(4, h[bsq] + 2)
    occ0 = set(own) | set(opp); occ1 = set(no) | set(eo)
    mob = lambda hh, w, occ: sum(1 for s in NB[w] if hh[s] < 4 and hh[s] - hh[w] <= 1 and s not in occ)
    thr = lambda hh, ws, occ: sum(1 for w in ws if hh[w] == 2 for s in NB[w] if hh[s] == 3 and s not in occ)
    nb_h = h2[bsq]
    r = dict(give_level=0, give_down=0)
    for s in builds:
        if h2[s] < 4:
            r["give_level"] += sum(1 for e in eo if ADJ[e][s] and h2[s] == h[e])
            r["give_down"] += sum(1 for e in eo if ADJ[e][s] and h2[s] < h[e])
    r["my_mob"] = sum(mob(h2, w, occ1) for w in no) - sum(mob(h, w, occ0) for w in own)
    r["op_mob"] = sum(mob(h2, e, occ1) for e in eo) - sum(mob(h, e, occ0) for e in opp)
    r["own_t"] = thr(h2, no, occ1) - thr(h, own, occ0)
    r["give_climb"] = sum(1 for e in eo if ADJ[e][bsq] and nb_h < 4 and nb_h - h[e] == 1)
    r["b_near_enemy"] = sum(1 for e in eo if ADJ[e][bsq])
    r["up_steps"] = sum(1 for s in NB[to] if s not in occ1 and h2[s] - h[to] == 1 and h2[s] < 4)
    r["enemy_dist"] = min(max(abs(to % 5 - e % 5), abs(to // 5 - e // 5)) for e in eo)
    r["wall_climb_h1"] = sum(1 for e in eo for s in builds if ADJ[e][s] and h[e] == 1 and h[s] == 2 and h2[s] >= 3)
    for k in ("ally_climb", "ally_level"): r[k] = 0
    for s in builds:
        a = h2[s]
        if a >= 4 or not ADJ[ally][s]: continue
        if a == h2[ally] + 1: r["ally_climb"] += 1
        elif a == h2[ally]: r["ally_level"] += 1
    return r
TERMS = ["ally_climb", "ally_level", "give_level", "give_down", "my_mob", "op_mob", "own_t", "give_climb", "b_near_enemy", "up_steps", "enemy_dist", "wall_climb_h1"]
inp = "\n".join(pos) + "\n"
for t in TERMS:
    out = subprocess.run([f"{LIB}/probe8.exe", "scores", "1", "liberty_order=1", "liberty_w_hs=0", "liberty_fix_swap=1",
                          f"liberty_w_{t}=1000"], input=inp, capture_output=True, text=True, check=True).stdout.splitlines()
    n = bad = nsp = 0; ex_bad = None; skip = set()
    rows = [l.split() for l in out]
    for p in pos:   # Pan nodes with a Pan win: score_moves returns early, rest unscored
        if any(r[0] == p and r[9] == "1" for r in rows) and p[51 if p[50] == "0" else 52] == "8": skip.add(p)
    for r in rows:
        p = r[0]; fr, to, bsq, ex, dome, fr2, to2, win, fit = map(int, r[2:11])
        if win or p in skip: continue
        want = 1000 * ref(p, fr, to, bsq, ex, dome, fr2, to2)[t]
        n += 1; h_, own_, opp_, gd_, _ = FT.parse(p); nsp += to in opp_
        if fit != want:
            bad += 1; ex_bad = ex_bad or (p, r[2:11], want)
    print(f"{t:14s} moves {n:6d} (swap/push {nsp}) mismatches {bad}" + (f"  e.g. {ex_bad}" if bad else ""), flush=True)
