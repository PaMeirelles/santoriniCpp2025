"""Knight (Davi 9.0.0) network on Paladini moves, batched on the GPU.

Davi splits a turn into decisions (engine/src/board.cpp in santorini-davi-visits):
  Prometheus: phase 3 pre-move build (650+sq) or pass (675), then the move phase.
  move phase 0: from*25+to (Artemis two steps and Old Hermes travel are one action).
  Hermes (new): a level first walk opens phase 4, the ally walks (from*25+to, may stay), then
                either worker builds (phase 1 with no active worker in the encoding).
  build phase 1: 625+sq.  Demeter / Hephaestus / Atlas then phase 2: 650+sq / pass / dome (676).
Full-move prior = product of the renormalised priors along that chain. Value after the move =
minus the network value of the next turn start (opponent to move).
Input encoding mirrors encode_board() in engine/src/evaluation.h (40 planes)."""
import os, numpy as np, torch

GODS = {**{str(i): i for i in range(10)}, "A": 10, "H": 11}
OLD_APOLLO, ARTEMIS, ATHENA, ATLAS, DEMETER, HEPHAESTUS, OLD_HERMES, MINOTAUR, PAN, PROMETHEUS, APOLLO, HERMES = range(12)
ADJ = [[(abs(a % 5 - b % 5) <= 1 and abs(a // 5 - b // 5) <= 1 and a != b) for b in range(25)] for a in range(25)]
PASS, DOME = 675, 676
_model = None


def model():
    global _model
    if _model is None:
        _model = torch.jit.load(os.environ.get("DAVI_NET", r"C:\Users\rafae\AppData\Local\Temp\claude\s\272711933266\scratchpad\knight\santorini_evaluator.pt"),
                                map_location="cuda")
        _model.eval()
    return _model


def parse(pos):
    h = [int(pos[2 * i]) for i in range(25)]
    g = [i for i in range(25) if pos[2 * i + 1] == "G"]
    b = [i for i in range(25) if pos[2 * i + 1] == "B"]
    turn = 1 if pos[50] == "0" else -1
    return h, g, b, turn, (GODS[pos[51]], GODS[pos[52]]), pos[53] == "1"


def god_planes(gods, turn):
    me, op = (gods[0], gods[1]) if turn == 1 else (gods[1], gods[0])
    mp = 8 + me if me < 10 else 36 + (me - 10)
    opp = 18 + op if op < 10 else 38 + (op - 10)
    return mp, opp


class Batch:
    """Collects encoded states; eval() returns (policy probs, values) per state id."""
    def __init__(self):
        self.rows = []

    def add(self, h, mine, opp, turn, gods, athena, phase, active=-1, origin=-1, prev=-1, prebuilt=False):
        mp, op = god_planes(gods, turn)
        pp = 35 if phase == 3 else (28 if phase == 4 else 28 + phase)
        self.rows.append((tuple(h), tuple(mine), tuple(opp), turn == 1, athena, mp, op, pp, active, origin, prev, prebuilt))
        return len(self.rows) - 1

    def eval(self, bs=4096):
        n = len(self.rows)
        P = np.zeros((n, 677), np.float32); V = np.zeros(n, np.float32)
        m = model()
        for s in range(0, n, bs):
            rows = self.rows[s:s + bs]; k = len(rows)
            X = np.zeros((k, 40, 25), np.float32)
            H = np.array([r[0] for r in rows], np.int64)
            ii, sq = np.nonzero((H >= 1) & (H <= 4))
            X[ii, H[ii, sq] - 1, sq] = 1
            for j, r in enumerate(rows):
                X[j, 4, list(r[1])] = 1; X[j, 5, list(r[2])] = 1
                if r[3]: X[j, 6] = 1
                if r[4]: X[j, 7] = 1
                X[j, r[5]] = 1; X[j, r[6]] = 1; X[j, r[7]] = 1
                if r[8] >= 0: X[j, 31, r[8]] = 1
                if r[9] >= 0: X[j, 32, r[9]] = 1
                if r[10] >= 0: X[j, 33, r[10]] = 1
                if r[11]: X[j, 34] = 1
            with torch.no_grad():
                pl, vl = m(torch.from_numpy(X.reshape(k, 40, 5, 5)).cuda())
                P[s:s + k] = torch.softmax(pl, 1).cpu().numpy()
                V[s:s + k] = (torch.sigmoid(vl) * 2 - 1).cpu().numpy().ravel()
        return P, V


def after_move(h, own, opp, god, fr, to, fr2=-1, to2=-1):
    """Worker squares after the walk (swap / push / Hermes second walk). Heights unchanged."""
    own = list(own); opp = list(opp)
    if to in opp and to != fr:
        k = opp.index(to)
        if god in (OLD_APOLLO, APOLLO):
            opp[k] = fr
        elif god == MINOTAUR:
            opp[k] = to + (to - fr)
    own[own.index(fr)] = to
    if fr2 >= 0 and to2 >= 0 and fr2 != to2:
        own[own.index(fr2)] = to2
    return own, opp


def node_states(pos, moves, B, with_value=True):
    """moves: [(fr, to, bsq, ex, dome, fr2, to2, winning)]. Adds every decision state to B.
    Returns per move (paths, post state id); a path is [(state id, action, legal-set key)].
    Equivalent decision orders are separate paths whose probabilities add up: Demeter's two builds in
    either order, Hermes' two walks in either order (Paladini lists each result once)."""
    h, g, b, turn, gods, athena = parse(pos)
    own, opp = (g, b) if turn == 1 else (b, g)
    god = gods[0] if turn == 1 else gods[1]
    cache = {}

    def sid(key, *a, **k):
        if key not in cache:
            cache[key] = B.add(*a, **k)
        return cache[key]

    out = []
    for (fr, to, bsq, ex, dome, fr2, to2, win) in moves:
        h0 = list(h); prebuilt = False; prev = -1; head = []
        if god == PROMETHEUS:
            s = sid(("pre",), h, own, opp, turn, gods, athena, 3)
            pre = ex if ex >= 0 else -1
            head.append((s, PASS if pre < 0 else 650 + pre, ("pre",)))
            if pre >= 0:
                h0[pre] += 1; prebuilt = True; prev = pre
            mroot = ("m", pre)
        else:
            mroot = ("m",)
        s0 = sid(mroot, h0, own, opp, turn, gods, athena, 0, -1, -1, prev, prebuilt)
        own1, opp1 = after_move(h0, own, opp, god, fr, to)
        if win:
            out.append(([head + [(s0, fr * 25 + to, mroot)]], None)); continue
        paths = []
        if god == HERMES and h0[to] == h0[fr]:
            ally = [w for w in own if w != fr][0]
            y = to2 if (fr2 >= 0 and to2 >= 0) else ally
            ownf, _ = after_move(h0, own1, opp1, god, ally, y) if y != ally else (own1, None)
            sb = sid(("hb", tuple(sorted(ownf))), h0, ownf, opp1, turn, gods, athena, 1, -1, -1, prev, prebuilt)
            build = (sb, 625 + bsq, ("hb", tuple(sorted(ownf))))
            for (a, a_to, c, c_to) in ((fr, to, ally, y), (ally, y, fr, to)):   # walk order a then c
                ownA, _ = after_move(h0, own, opp, god, a, a_to) if a_to != a else (list(own), None)
                s4 = sid(("h2", a, a_to), h0, ownA, opp, turn, gods, athena, 4, a_to, a, prev, prebuilt)
                paths.append(head + [(s0, a * 25 + a_to, mroot), (s4, c * 25 + c_to, ("h2", a, a_to)), build])
            mkey = None
        else:
            mkey = mroot + (fr, to)
            s1 = sid(("b",) + mkey, h0, own1, opp1, turn, gods, athena, 1, to, fr, prev, prebuilt)
            orders = [(bsq, ex)]
            if god == DEMETER and ex >= 0 and ex != bsq:
                orders.append((ex, bsq))
            for (b1, b2) in orders:
                steps = head + [(s0, fr * 25 + to, mroot), (s1, 625 + b1, ("b",) + mkey)]
                if god in (DEMETER, HEPHAESTUS, ATLAS):
                    h1 = list(h0); h1[b1] = min(4, h1[b1] + 1)
                    s2 = sid(("x",) + mkey + (b1,), h1, own1, opp1, turn, gods, athena, 2, to, fr, b1, prebuilt)
                    if god == ATLAS:
                        a = DOME if (dome and h[bsq] < 3) else PASS
                    elif god == HEPHAESTUS:
                        a = 650 + bsq if ex == bsq else PASS
                    else:
                        a = 650 + b2 if b2 >= 0 else PASS
                    steps.append((s2, a, ("x",) + mkey + (b1,)))
                paths.append(steps)
        # board after the whole turn
        hf = list(h0)
        if god == HERMES and h0[to] == h0[fr]:
            own1 = ownf
        hf[bsq] = min(4, hf[bsq] + 1)
        if god == ATLAS and dome:
            hf[bsq] = 4
        if god == HEPHAESTUS and ex == bsq:
            hf[bsq] = min(4, hf[bsq] + 1)
        if god == DEMETER and ex >= 0 and ex != bsq:
            hf[ex] = min(4, hf[ex] + 1)
        post = None
        if with_value:
            ath = god == ATHENA and h[to] > h[fr]
            ogod = gods[1] if turn == 1 else gods[0]
            post = B.add(hf, opp1, own1, -turn, gods, ath, 3 if ogod == PROMETHEUS else 0)
        out.append((paths, post))
    return out


def full_priors(out, P, V):
    """Per move: log full-move prior (sum over equivalent decision orders; each decision renormalised over
    the actions the node's move list reaches at that state), log move-phase prior of the first path,
    value after the move (mover's view; 1 for a winning move)."""
    legal = {}
    for paths, _ in out:
        for steps in paths:
            for s, a, key in steps:
                legal.setdefault(s, set()).add(a)
    lp, lm, va = [], [], []
    for paths, post in out:
        tot = 0.0; mv = None
        for steps in paths:
            l = 0.0
            for s, a, key in steps:
                acts = list(legal[s]); z = P[s, acts].sum()
                p = P[s, a] / z if z > 0 else 1.0 / len(acts)
                l += np.log(max(p, 1e-12))
                if mv is None and a < 625 and key[0] == "m":
                    mv = np.log(max(p, 1e-12))
            tot += np.exp(l)
        lp.append(np.log(max(tot, 1e-300))); lm.append(mv if mv is not None else 0.0)
        va.append(1.0 if post is None else -float(V[post]))
    return np.array(lp), np.array(lm), np.array(va)
