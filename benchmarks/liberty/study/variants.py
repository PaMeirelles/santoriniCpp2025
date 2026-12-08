"""(variants) Offline ordering metrics of every Liberty variant that played games, on the game-position labels
(cut-relevant nodes of held-out roots, root % 5 == 0; slim/body weights were fitted on the other roots).
Reported overall, at depth >= 4 (where the engine uses the fitted score) and at depth <= 3."""
import json, numpy as np
from lib import *
reg = json.load(open("C:/Users/rafae/PycharmProjects/santoriniMediator/engines/registry.json"))["engines"]
grid = json.load(open("C:/santorini/worktrees/liberty/tuning/spsa/liberty_body_grid.json"))
grid3 = json.load(open("C:/santorini/worktrees/liberty/tuning/spsa/liberty_slim_grid3.json"))
V = {"mlist_d4": reg["Paladini_20.0.0_Liberty_mlist_d4"]["options"],
     "merged_d4": reg["Paladini_20.0.0_Liberty_merged_d4"]["options"],
     "slim2_none": grid3["slim2_none"], "slim2_shared": grid3["slim2_shared"],
     "body12": grid["body12"], "body12_vac01": grid["body12_vac01"]}
SIMPLE = ["hs", "block", "dn", "fh", "th", "nb_h", "bh", "dome", "extra", "give_climb", "give_win", "dome_block",
          "b_near_ally", "b_near_enemy", "up_steps", "enemy_dist", "wall_climb_h0", "wall_climb_h1", "wall_threat2",
          "occ12", "vac12", "occ01", "vac01"]
fhv, thv = F("fh").astype(int), F("th").astype(int)

def score(p):
    s = np.zeros(len(node))
    for k in SIMPLE:
        w = p.get(f"liberty_w_{k}", 800 if k == "hs" else 0)
        if w: s += w * F(k)
    for a in range(4):
        for b in range(4):
            w = p.get(f"liberty_w_ht_{a}{b}", 0)
            if w: s += w * ((fhv == a) & (thv == b))
    dcv = DER["dc"]
    for k in range(12):
        w = p.get(f"liberty_w_dc_{k}", 0)
        if w: s += w * dcv * (god == k)
        w = p.get(f"liberty_w_power_{k}", 0)
        if w: s += w * power * (god == k)
    return s

keys = {"fiesta": -order.astype(float)}
for name, p in V.items():
    s = score(p)
    if name == "merged_d4":
        keys[name] = s + 1000 * killer
    else:
        keys[name] = s + 1e9 * killer
keys["mw_d4"] = score(V["mlist_d4"]) + 1e9 * killer + 1e10 * climber   # separate lists: climbers first
