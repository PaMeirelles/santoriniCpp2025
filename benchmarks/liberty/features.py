"""Per-move ordering features from nodes_*.jsonl -> npz (one row per non-TT move)."""
import json, sys
import numpy as np

FIX_SWAP = True     # False reproduces the feats3 features (enemy on its old square after a swap/push)
GOD_NOW = [0]       # mover god of the node being featurised
ADJ = [[(abs(a % 5 - b % 5) <= 1 and abs(a // 5 - b // 5) <= 1 and a != b) for b in range(25)] for a in range(25)]
NB = [[b for b in range(25) if ADJ[a][b]] for a in range(25)]
HS = [[0, 1, 3, 0], [-1, 0, 2, 4], [-2, -1, 0, 4], [-1, 0, 2, 0]]
DN = [9, 12, 15, 12, 9, 12, 16, 20, 16, 12, 15, 20, 25, 20, 15, 12, 16, 20, 16, 12, 9, 12, 15, 12, 9]
GODS = {**{str(i): i for i in range(10)}, "A": 10, "H": 11}

def parse(pos):
    h = [int(pos[2 * i]) for i in range(25)]
    g = [i for i in range(25) if pos[2 * i + 1] == "G"]
    b = [i for i in range(25) if pos[2 * i + 1] == "B"]
    turn = pos[50]
    gods = (GODS[pos[51]], GODS[pos[52]])
    own, opp = (g, b) if turn == "0" else (b, g)
    god = gods[0] if turn == "0" else gods[1]
    ogod = gods[1] if turn == "0" else gods[0]
    return h, own, opp, god, ogod

def threats(h, workers, occupied):
    """(worker on h2, free adjacent h3) pairs: immediate climbing wins."""
    n = 0
    for w in workers:
        if h[w] == 2:
            n += sum(1 for s in NB[w] if h[s] == 3 and s not in occupied)
    return n

def mobility(h, w, occupied):
    return sum(1 for s in NB[w] if h[s] < 4 and h[s] - h[w] <= 1 and s not in occupied)

NAMES = []
def feats(h, own, opp, m):
    kind, score, fr, to, bsq, ex, dome, fr2, to2, win = m[:10]
    god = GOD_NOW[0]
    fh, th = h[fr], h[to]
    killer = score >= 700000
    hs = HS[fh][th]
    dn = DN[to] - DN[fr]
    block = 0 if killer else (score - hs * 800 - dn) / 10.0
    # board after the move
    h2 = h[:]
    # Hermes: the ally walk (fr2 -> to2) applies to the ally's original square (the mover may step into it)
    new_own = [to if w == fr else (to2 if (fr2 >= 0 and w == fr2) else w) for w in own]
    new_opp = list(opp)
    if FIX_SWAP and to in opp:   # Apollo swap / Minotaur push: the enemy's square after the move (engine liberty_fix_swap)
        k = opp.index(to)
        if god in (0, 10):
            new_opp[k] = fr
        elif god == 7:
            new_opp[k] = 2 * to - fr
    builds = [bsq] + ([ex] if ex >= 0 and ex != bsq else [])
    for s in builds:
        h2[s] = 4 if dome else min(4, h2[s] + 1)
    if ex >= 0 and ex == bsq:
        h2[bsq] = min(4, h[bsq] + 2)
    occ_before = set(own) | set(opp)
    occ_after = set(new_own) | set(new_opp)
    bh = h[bsq]
    nb_h = h2[bsq]
    ally = [w for w in new_own if w != to]
    gives_enemy_climb = sum(1 for e in new_opp if ADJ[e][bsq] and nb_h < 4 and nb_h - h[e] == 1)
    gives_enemy_win = sum(1 for e in new_opp for s in builds if ADJ[e][s] and h[e] == 2 and h2[s] == 3)
    dome_enemy_win = sum(1 for e in new_opp for s in builds if ADJ[e][s] and h[e] == 2 and h[s] == 3 and h2[s] == 4)
    give_level = sum(1 for e in new_opp for s in builds if ADJ[e][s] and h2[s] < 4 and h2[s] == h[e])
    give_down = sum(1 for e in new_opp for s in builds if ADJ[e][s] and h2[s] < 4 and h2[s] < h[e])
    own_t_before = threats(h, own, occ_before)
    own_t_after = threats(h2, new_own, occ_after)
    opp_t_before = threats(h, opp, occ_before)
    opp_t_after = threats(h2, new_opp, occ_after)
    my_mob = sum(mobility(h2, w, occ_after) for w in new_own)
    op_mob = sum(mobility(h2, e, occ_after) for e in new_opp)
    my_mob0 = sum(mobility(h, w, occ_before) for w in own)
    op_mob0 = sum(mobility(h, e, occ_before) for e in opp)
    build_near_enemy = sum(1 for e in new_opp if ADJ[e][bsq])
    build_near_ally = sum(1 for a in ally if ADJ[a][bsq])
    enemy_dist = min(max(abs(to % 5 - e % 5), abs(to // 5 - e // 5)) for e in new_opp)
    enemy_dist_before = min(max(abs(fr % 5 - e % 5), abs(fr // 5 - e // 5)) for e in opp)
    jump = float(not ADJ[fr][to])          # Artemis double move (or Old Hermes travel)
    swap_push = float(to in opp)           # Apollo swap / Minotaur push
    up_steps_after = sum(1 for s in NB[to] if s not in occ_after and h2[s] - th == 1 and h2[s] < 4)
    # walling: a build that takes an up-step away from an enemy (square was enemy height + 1, now 2+ above or domed)
    wall_climb_h0 = sum(1 for e in new_opp for s in builds if ADJ[e][s] and h[e] == 0 and h[s] == 1 and h2[s] >= 2)
    wall_climb_h1 = sum(1 for e in new_opp for s in builds if ADJ[e][s] and h[e] == 1 and h[s] == 2 and h2[s] >= 3)
    # two-step threat walled: an h3 next to a free h2 that an enemy on h1+ can step onto gets domed
    wall_threat2 = sum(1 for s in builds if h[s] == 3 and h2[s] == 4 and any(
        h[t] == 2 and t not in occ_before and any(ADJ[e][t] and h[e] >= 1 for e in new_opp) for t in NB[s]))
    # body blocking (user 2026-12-08): own worker stands on / leaves the square an enemy could step up to.
    # Primary walk only; swap/push moves and a worker that stays put get none. Vacated square counts only if it stays free at the same height.
    if to in opp or to == fr:
        occ12 = vac12 = occ01 = vac01 = 0
    else:
        fr_free = fr not in new_own
        occ12 = sum(1 for e in opp if ADJ[e][to] and h[e] == 1 and h[to] == 2)
        vac12 = sum(1 for e in opp if fr_free and ADJ[e][fr] and h[e] == 1 and h2[fr] == 2)
        occ01 = sum(1 for e in opp if ADJ[e][to] and h[e] == 0 and h[to] == 1)
        vac01 = sum(1 for e in opp if fr_free and ADJ[e][fr] and h[e] == 0 and h2[fr] == 1)
    # full-turn change of enemy up-steps / level steps (analysis only)
    def rel(hh, occ, es):
        up = lv = 0
        for e in es:
            for s_ in NB[e]:
                if s_ in occ or hh[s_] >= 4: continue
                up += hh[s_] - hh[e] == 1; lv += hh[s_] == hh[e]
        return up, lv
    u0, l0 = rel(h, occ_before, opp); u1, l1 = rel(h2, occ_after, new_opp)
    f = [score / 800.0 if not killer else 0.0, float(killer), float(kind == 1), hs, block / 10.0, dn / 10.0,
         fh, th, th - fh, bh, nb_h, float(dome), float(ex >= 0),
         gives_enemy_climb, gives_enemy_win, dome_enemy_win,
         own_t_after - own_t_before, own_t_after, opp_t_after - opp_t_before, opp_t_after, float(opp_t_before > 0),
         my_mob - my_mob0, op_mob - op_mob0, op_mob, build_near_enemy, build_near_ally, enemy_dist,
         up_steps_after, float(fr2 >= 0), wall_climb_h0, wall_climb_h1, wall_threat2,
         enemy_dist_before, jump, swap_push, occ12, vac12, occ01, vac01, u1 - u0, l1 - l0, give_level, give_down]
    return f

NAMES = ["base", "killer", "climber", "hs", "block", "dn", "fh", "th", "dh", "bh", "nb_h", "dome", "extra",
         "give_climb", "give_win", "dome_block", "own_t_d", "own_t", "opp_t_d", "opp_t", "opp_threat_before",
         "my_mob_d", "op_mob_d", "op_mob", "b_near_enemy", "b_near_ally", "enemy_dist", "up_steps", "hermes2",
         "wall_climb_h0", "wall_climb_h1", "wall_threat2", "enemy_dist_before", "jump", "swap_push",
         "occ12", "vac12", "occ01", "vac01", "op_up_d2", "op_lvl_d2", "give_level", "give_down"]

if __name__ == "__main__":
    src, out = sys.argv[1], sys.argv[2]
    X, node, cut, val, order, kind, root, god, depth, ttcut = [], [], [], [], [], [], [], [], [], []
    for ni, line in enumerate(open(src)):
        r = json.loads(line)
        h, own, opp, g, og = parse(r["pos"])
        GOD_NOW[0] = g
        ms = r["m"]
        if not ms:
            continue
        has_tt = ms[0][0] == 0
        tc = ms[0][10] if has_tt else -1
        for oi, m in enumerate(ms):
            if m[0] == 0:
                continue
            X.append(feats(h, own, opp, m)); node.append(ni); cut.append(m[10]); val.append(m[11])
            order.append(oi); kind.append(m[0]); root.append(r["root"]); god.append(g); depth.append(r["d"])
            ttcut.append(tc)
    np.savez_compressed(out, X=np.array(X, np.float32), node=np.array(node), cut=np.array(cut, np.int8),
                        val=np.array(val), order=np.array(order), kind=np.array(kind, np.int8),
                        root=np.array(root), god=np.array(god, np.int8), depth=np.array(depth, np.int8),
                        ttcut=np.array(ttcut, np.int8), names=np.array(NAMES))
    print(len(X), "rows", ni + 1, "nodes")
