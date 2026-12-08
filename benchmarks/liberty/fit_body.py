"""Body-blocking terms on top of slim2/shared (user 2026-12-08). Same fit as fit_slim.py; held-out roots.
Variants step by step; prints held-out loss, first-cutter metrics and integer weights (dome_block = 1000)."""
import json, numpy as np
exec(open('redundancy.py').read().split('print("== within-node overlap")')[0])
g = god.astype(int)
D = F("enemy_dist") - F("enemy_dist_before")
fh, th = F("fh").astype(int), F("th").astype(int)
power = np.where(np.isin(g, [4, 5, 9]), F("extra"), 0) + np.where(g == 3, F("dome"), 0) \
      + np.where(np.isin(g, [0, 7, 10]), F("swap_push"), 0) + np.where(np.isin(g, [1, 6]), F("jump"), 0) \
      + np.where(g == 11, F("hermes2"), 0)
present = sorted(set(g.tolist()))
COMMON = ["block", "dn", "nb_h", "give_climb", "give_win", "dome_block", "b_near_ally", "up_steps",
          "wall_climb_h0", "wall_climb_h1"]
cells = {f"ht_{a}{b}": ((fh == a) & (th == b)).astype(float) for a in range(4) for b in range(4) if (a, b) != (0, 0)}
pw = {f"power_{k}": power * (g == k) for k in present if k != 10 and (power * (g == k)).any()}
SLIM = {**cols(COMMON), **cells, **pw}
body12 = F("occ12") - F("vac12")
V = {
    "shared": {"dc_all": D},
    "shared+body12": {"dc_all": D, "body12": body12},
    "shared+occ12,vac12": {"dc_all": D, "occ12": F("occ12"), "vac12": F("vac12")},
    "shared+body12+vac01": {"dc_all": D, "body12": body12, "vac01": F("vac01")},
    "shared+body12+occ01,vac01": {"dc_all": D, "body12": body12, "occ01": F("occ01"), "vac01": F("vac01")},
    "none+body12": {"body12": body12},
    "shared+fullturn up,lvl": {"dc_all": D, "op_up_d2": F("op_up_d2"), "op_lvl_d2": F("op_lvl_d2")},
    "shared+body12+fullturn": {"dc_all": D, "body12": body12, "op_up_d2": F("op_up_d2"), "op_lvl_d2": F("op_lvl_d2")},
}
print("rows", len(cut), "cut-relevant nodes", int(cut_rel.sum()), "held-out", int((cut_rel & test).sum()))
for a, b in [("occ12", "vac12"), ("occ01", "vac01")]:
    print(f"  moves with {a}>0: {100*np.mean(F(a)>0):.2f}%  {b}>0: {100*np.mean(F(b)>0):.2f}%")
out = {}
for tag, extra in V.items():
    cs = {**SLIM, **extra}
    M = np.c_[[c for c in cs.values()]].T
    mu_, sd_ = M.mean(0), M.std(0) + 1e-6
    Zs = (M - mu_) / sd_
    r = minimize(lambda w: loss_grad(w, Zs, cut_rel & ~test, 1e-3), np.zeros(M.shape[1]), jac=True,
                 method="L-BFGS-B", options={"maxiter": 1000})
    w = r.x / sd_
    held = loss_grad(r.x, Zs, cut_rel & test, 0)[0]
    f = first_cut_index(key(M @ w)); fi = f[cut_rel & test]
    scale = 1000 / abs(w[list(cs).index("dome_block")])
    ints = {k: int(round(v * scale)) for k, v in zip(cs, w)}
    shown = {k: ints[k] for k in extra}
    shown.update({k: ints[k] for k in ("wall_climb_h1", "wall_climb_h0", "give_climb")})
    print(f"{tag:28s} held-out loss {held:.4f}  first-move {100*np.mean(fi==1):4.1f}%  mean first {fi.mean():5.2f}  {shown}", flush=True)
    out[tag] = ints
json.dump(out, open("results/body_weights.json", "w"), indent=1)
