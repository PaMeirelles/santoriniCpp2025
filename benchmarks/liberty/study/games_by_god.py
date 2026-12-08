"""Per-god / per-matchup decomposition of Liberty round-robin pair results.
Pair on start s (gray god G, blue god H): A plays G as gray, then H as blue. y = A's pair points - 1 (in -1..1).
Linear model: y = d_G + d_H + noise, d_X = A's edge over B when playing god X (fraction of a game).
Elo per god ~ 400/ln10 * 4 * d_X / 2 (pair score p = 0.5 + d/... ) -> reported as score points per game."""
import json, math, sys, itertools, numpy as np
from collections import defaultdict
R = "C:/santorini/worktrees/liberty/tuning/spsa/runs"
GODC = {**{str(i): i for i in range(10)}, "A": 10, "H": 11}
GN = ["OldApollo", "Artemis", "Athena", "Atlas", "Demeter", "Hephaestus", "OldHermes", "Minotaur", "Pan", "Prometheus", "Apollo", "Hermes"]

def load(run, a, b):
    out = []
    for l in open(f"{R}/{run}/pairs.jsonl"):
        if not l.strip(): continue
        r = json.loads(l)
        if {r["a"], r["b"]} != {a, b}: continue
        s1, s2 = r["scores"]
        if r["a"] == b: s1, s2 = 1 - s1, 1 - s2      # orient: A = first argument
        out.append((GODC[r["start"][51]], GODC[r["start"][52]], s1, s2, r["start"]))
    return out

def elo(p):
    p = min(max(p, 1e-3), 1 - 1e-3); return -400 * math.log10(1 / p - 1)

def analyse(title, pairs):
    n = len(pairs)
    if n == 0: print(title, "no pairs"); return
    y = np.array([s1 + s2 - 1 for _, _, s1, s2, _ in pairs], float)
    sweeps_a = sum(1 for p in pairs if p[2] + p[3] == 2); sweeps_b = sum(1 for p in pairs if p[2] + p[3] == 0)
    score = (y.mean() + 1) / 2
    se = y.std(ddof=1) / math.sqrt(n) / 2
    print(f"\n=== {title}: {n} pairs, A pair score {100*score:.1f}% ({elo(score):+.0f} Elo, se {elo(0.5+se):.0f}); "
          f"A sweeps {sweeps_a}, B sweeps {sweeps_b}, splits {n - sweeps_a - sweeps_b}")
    gods = sorted({p[0] for p in pairs} | {p[1] for p in pairs})
    gi = {g: i for i, g in enumerate(gods)}
    A = np.zeros((n, len(gods)))
    for k, (G, H, *_ ) in enumerate(pairs):
        A[k, gi[G]] += 1; A[k, gi[H]] += 1
    d, *_ = np.linalg.lstsq(A, y, rcond=None)
    resid = y - A @ d; s2 = resid @ resid / (n - len(gods))
    cov = s2 * np.linalg.pinv(A.T @ A); sd = np.sqrt(np.diag(cov))
    print("  per god (A's edge when playing it, percent of a game; z):")
    for g in gods:
        i = gi[g]; print(f"    {GN[g]:10s} {100*d[i]:+6.1f}%  (se {100*sd[i]:4.1f}, z {d[i]/sd[i]:+5.2f})  pairs {int(A[:, i].astype(bool).sum())}")
    # matchup heterogeneity: per unordered matchup mean y; compare spread with a permutation null
    by = defaultdict(list)
    for (G, H, s1, s2, _), yy in zip(pairs, y):
        by[tuple(sorted((G, H)))].append(yy)
    means = {k: np.mean(v) for k, v in by.items() if len(v) >= 4}
    if means:
        obs = np.var(list(means.values()))
        rng = np.random.default_rng(0); keys = [k for k in by if len(by[k]) >= 4]
        pool = np.concatenate([by[k] for k in keys]); sizes = [len(by[k]) for k in keys]
        null = []
        for _ in range(2000):
            rng.shuffle(pool); c = np.cumsum([0] + sizes)
            null.append(np.var([pool[c[i]:c[i + 1]].mean() for i in range(len(keys))]))
        p = np.mean(np.array(null) >= obs)
        worst = sorted(means.items(), key=lambda kv: kv[1])[:5]; best = sorted(means.items(), key=lambda kv: -kv[1])[:5]
        print(f"  matchups with >=4 pairs: {len(means)}; spread of matchup means vs shuffled null p={p:.3f}")
        print("    worst for A:", ", ".join(f"{GN[a]}-{GN[b]} {100*(m+1)/2:.0f}% (n={len(by[(a, b)])})" for (a, b), m in worst))
        print("    best for A: ", ", ".join(f"{GN[a]}-{GN[b]} {100*(m+1)/2:.0f}% (n={len(by[(a, b)])})" for (a, b), m in best))
    return d, gods

runs = {}
fit_vs_fiesta = load("rr_liberty_nodes", "merged_d4", "fiesta") + load("rr_liberty_ladder", "mw_d4", "fiesta") \
    + load("rr_liberty_ladder", "mlist_d4", "fiesta")
analyse("fitted (merged/mw/mlist) vs Fiesta, node budgets", fit_vs_fiesta)
analyse("merged_d4 vs Fiesta, 60 s clock", load("rr_liberty_t60", "merged_d4", "fiesta"))
analyse("fitted vs Fiesta, nodes + clock pooled", fit_vs_fiesta + load("rr_liberty_t60", "merged_d4", "fiesta"))
analyse("slim2_shared vs mlist_d4_v4 (quarter)", load("rr_liberty_slim_q3", "slim2_shared", "mlist_d4_v4"))
analyse("slim2_none vs mlist_d4_v4 (quarter)", load("rr_liberty_slim_q3", "slim2_none", "mlist_d4_v4"))
analyse("slim2_shared vs slim2_none = distance term (quarter)", load("rr_liberty_slim_q3", "slim2_shared", "slim2_none"))
analyse("body12 vs slim2_shared (quarter, in progress)", load("rr_liberty_body_q", "body12", "slim2_shared"))
analyse("body12_vac01 vs slim2_shared (quarter, in progress)", load("rr_liberty_body_q", "body12_vac01", "slim2_shared"))
