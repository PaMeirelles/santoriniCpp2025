import numpy as np
exec(open("ally.py").read().split("models = {")[0])
NEW = [c for c in BASE if c not in ("nb_h", "b_near_ally")] + ["ally_climb", "ally_level"]
def run(cols):
    M = np.column_stack([col_(c) for c in cols]); WC, WL, lc, ll, fk = [], [], np.full(nn, np.nan), np.full(nn, np.nan), np.full(nn, -1)
    for f in FO:
        wc = fit(S2(cutnodes & ~f, M)); wl = fit(S2(allnodes & ~f, M, TL), l2=1e-4, maxiter=400); WC.append(wc); WL.append(wl)
        te = S2(cutnodes & f, M); lc[te.nodes] = te.node_loss(te.M @ wc)
        fk[te.nodes] = first_cut(te, te.M @ wc, killer[(cutnodes & f)[nid] & keep])
        tl = S2(allnodes & f, M, TL); ll[tl.nodes] = tl.node_loss(tl.M @ wl)
    return np.array(WC), np.array(WL), np.nanmean(lc[cutnodes]), np.nanmean(ll[allnodes]), np.mean(fk[cutnodes])
FO = folds()
WC, WL, lc, ll, fk = run(NEW)
_, _, lc2, ll2, fk2 = run(NEW + ["nb_h"])
print(f"{len(NEW)} terms. Adding build height back: cut {1000*(lc-lc2):+.1f} mnat, Lord {1000*(ll-ll2):+.1f} mnat, first cutter {fk:.2f} -> {fk2:.2f}")
sd = np.array([col_(c)[allnodes[nid] & keep].std() for c in NEW])
wc, wl = WC.mean(0), WL.mean(0); ec, el = WC.std(0), WL.std(0)
big = np.abs(wc * sd) > 0.03
k = np.sum(wc[big] * wl[big] * sd[big] ** 2) / np.sum(wl[big] ** 2 * sd[big] ** 2)
print(f"Lord scale factor {k:.2f}; columns: per-sd weight cut, Lord (rescaled), ratio cut/Lord, then raw nats per unit cut, Lord rescaled, fold spread")
for j in np.argsort(-np.abs(wc * sd)):
    a, b = wc[j] * sd[j], k * wl[j] * sd[j]
    r = a / b if b else float("nan")
    flag = "SIGN" if np.sign(a) != np.sign(b) and max(abs(a), abs(b)) > 0.03 else ("SIZE" if (r > 2 or r < 0.5) and max(abs(a), abs(b)) > 0.03 else "")
    print(f"  {NEW[j]:14s} {a:+.3f} {b:+.3f}  x{r:5.2f}   raw {wc[j]:+.3f} {k*wl[j]:+.3f}  (+-{ec[j]:.3f} / {k*el[j]:.3f})  {flag}")
