"""Fit the slim feature set (user-reviewed 2026-12-07) for the single-list, killers-on-top structure.
Variants: distance term none / shared / per mover god. Prints engine setoption strings."""
import json, numpy as np
exec(open('redundancy.py').read().split('print("== within-node overlap")')[0])
g = god.astype(int)
D = F("enemy_dist") - F("enemy_dist_before")
fh, th = F("fh").astype(int), F("th").astype(int)
# power used, per mover god: extra build (Demeter 4, Hephaestus 5, Prometheus 9), Atlas dome (3),
# swap/push (old Apollo 0, Minotaur 7), double move (Artemis 1, old Hermes 6)
# + new Apollo swap (10), Hermes second walk (11)
power = np.where(np.isin(g, [4, 5, 9]), F("extra"), 0) + np.where(g == 3, F("dome"), 0)       + np.where(np.isin(g, [0, 7, 10]), F("swap_push"), 0) + np.where(np.isin(g, [1, 6]), F("jump"), 0)       + np.where(g == 11, F("hermes2"), 0)
present = sorted(set(g.tolist()))
COMMON = ["block", "dn", "nb_h", "give_climb", "give_win", "dome_block", "b_near_ally", "up_steps",
          "wall_climb_h0", "wall_climb_h1"]
cells = {f"ht_{a}{b}": ((fh == a) & (th == b)).astype(float) for a in range(4) for b in range(4) if (a, b) != (0, 0)}
DROP_POWER = {10}   # new Apollo swap: fitted ~0 (user 2026-12-07: drop it)
pw = {f"power_{k}": power * (g == k) for k in present if k not in DROP_POWER and (power * (g == k)).any()}
dist = {"none": {}, "shared": {"dc_all": D}}   # per-god split dropped: worse held-out on game positions
out = {}
for tag, dc in dist.items():
    cs = {**cols(COMMON), **cells, **pw, **dc}
    M = np.c_[[c for c in cs.values()]].T
    mu_, sd_ = M.mean(0), M.std(0) + 1e-6
    Zs = (M - mu_) / sd_
    r = minimize(lambda w: loss_grad(w, Zs, cut_rel & ~test, 1e-3), np.zeros(M.shape[1]), jac=True,
                 method="L-BFGS-B", options={"maxiter": 1000})
    w = r.x / sd_
    held = loss_grad(r.x, Zs, cut_rel & test, 0)[0]
    f = first_cut_index(key(M @ w)); fi = f[cut_rel & test]
    scale = 1000 / np.max(np.abs(w[[i for i, k in enumerate(cs) if not k.startswith("ht_")]]))
    ints = {k: int(round(v * scale)) for k, v in zip(cs, w)}
    print(f"slim/{tag:8s} held-out loss {held:.4f}  first-move {100*np.mean(fi==1):4.1f}%  mean first {fi.mean():5.2f}  beyond2 {100*np.mean(fi>2):4.1f}%")
    print("   ", ints)
    out[tag] = ints
json.dump(out, open(os.environ.get("LIBERTY_WOUT", "results/slim_weights.json"), "w"), indent=1)
print("gods present:", present)
