"""Where does the 'approach the enemy' ordering signal come from? Split by node context and by god."""
import numpy as np
exec(open('redundancy.py').read().split('print("== within-node overlap")')[0])
g = god.astype(int)
D = F("enemy_dist") - F("enemy_dist_before")
SLIM = without("fh", "b_near_enemy", "enemy_dist")
GN = ["OldApollo", "Artemis", "Athena", "Atlas", "Demeter", "Hephaestus", "OldHermes", "Minotaur", "Pan", "Prometheus"]
threat_node = (np.add.reduceat(X[:, col["opp_threat_before"]], starts) > 0)
own_threat = np.maximum.reduceat(X[:, col["own_t"]] - X[:, col["own_t_d"]], starts) > 0   # own threats before the move
print(f"nodes with an enemy win threat: {threat_node.mean():.1%}; with own threat: {own_threat.mean():.1%}")
print("== the effect alone vs in context")
fit(cols(SLIM, {"dist_change": D}), "slim + dist_change", ("dist_change",))
ctx = {"dc_threatened": D * threat_node[nid], "dc_quiet": D * ~threat_node[nid]}
fit(cols(SLIM, ctx), "dist_change split: enemy threatens or not", tuple(ctx))
toward_threat = {"dc_x_opp_t_d": D * F("opp_t_d")}
fit(cols(SLIM, {"dist_change": D, "opp_t_d": F("opp_t_d")}), "+ enemy threat change after move", ("dist_change", "opp_t_d"))
fit(cols(SLIM, {"dist_change": D, "opp_t_d": F("opp_t_d"), "op_mob_d": F("op_mob_d"), "my_mob_d": F("my_mob_d")}),
    "+ threat change + mobility changes", ("dist_change", "opp_t_d", "op_mob_d", "my_mob_d"))
print("== raw: cut rate of approaching / keeping / retreating moves (non-killer, cut-relevant nodes)")
rel = cut_rel[nid] & ~kill
for name, m in [("approach", D < 0), ("same", D == 0), ("retreat", D > 0)]:
    for tn in (True, False):
        mm = rel & m & (threat_node[nid] == tn)
        print(f"  {name:8s} enemy threatens={tn!s:5s}: moves {mm.sum():7d}  cut rate {cut[mm].mean():.3f}")
print("== by mover god")
pg = {f"dc_{GN[k]}": D * (g == k) for k in range(10)}
fit(cols(SLIM, pg), "dist_change per mover god", tuple(pg))
pq = {f"dq_{GN[k]}": D * (g == k) * ~threat_node[nid] for k in range(10)}
pt = {"dc_threatened": D * threat_node[nid]}
fit(cols(SLIM, {**pq, **pt}), "per god when not threatened + one threatened term", tuple(pq) + tuple(pt))
