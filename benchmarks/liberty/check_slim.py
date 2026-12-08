import subprocess, sys, numpy as np
from features import parse, feats, NAMES
from slim_params import params
tag = sys.argv[1] if len(sys.argv) > 1 else "per_god"
p = params(tag)
import os
pos = [l.split()[-1] for l in open(os.environ.get("LIBERTY_CHECKPOS", "../nullmove/positions.txt"))][::20]
out = subprocess.run([os.environ.get("LIBERTY_PROBE", "./probe6.exe"), "scores", "0"] + [f"{k}={v}" for k, v in p.items()],
                     input="\n".join(pos) + "\n", capture_output=True, text=True, check=True).stdout.split("\n")
col = {n: i for i, n in enumerate(NAMES)}
bad = n = 0
bygod = {}
for line in out:
    if not line: continue
    t = line.split(); ps = t[0]; v = list(map(int, t[1:]))
    score, fr, to, b, ex, dome, fr2, to2, win, eng = v
    if win: continue
    h, own, opp, god, _ = parse(ps)
    f = feats(h, own, opp, [2, score, fr, to, b, ex, dome, fr2, to2, win])
    F = lambda k: f[col[k]]
    s = 0.0
    for k in ["block", "dn", "nb_h", "give_climb", "give_win", "dome_block", "b_near_ally", "up_steps", "wall_climb_h0", "wall_climb_h1"]:
        s += p.get(f"liberty_w_{k}", 0) * F(k)
    s += p.get(f"liberty_w_ht_{int(F('fh'))}{int(F('th'))}", 0)
    s += p.get(f"liberty_w_dc_{god}", 0) * (F("enemy_dist") - F("enemy_dist_before"))
    pw = {4: F("extra"), 5: F("extra"), 9: F("extra"), 3: F("dome"), 0: F("swap_push"), 7: F("swap_push"), 10: F("swap_push"), 1: F("jump"), 6: F("jump"), 11: F("hermes2")}.get(god, 0)
    s += p.get(f"liberty_w_power_{god}", 0) * pw
    for k in ("occ12", "vac12", "occ01", "vac01"):
        s += p.get(f"liberty_w_{k}", 0) * F(k)
    n += 1
    if abs(round(s) - eng) > 1:
        bad += 1
        bygod[god] = bygod.get(god, 0) + 1
        if bad <= 3: print("MISMATCH", fr2, to2, ps, god, fr, to, b, ex, dome, "py", round(s), "engine", eng)
print(f"{tag}: {n} moves checked, {bad} mismatches", bygod)
