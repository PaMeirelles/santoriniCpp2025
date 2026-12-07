import sys, numpy as np
exec(open("fit_engine.py").read().split('report2("baseline')[0])
def fitrep(label, feats, ev, keyf):
    w, s = fit_cols(feats, ev)
    report(label, keyf(s) - order * 1e-7)
    ref = np.max(np.abs(w))
    print("   weights:", {f: round(float(wi / ref * 1000)) for f, wi in zip(feats + (["eval/100"] if ev else []), w)})
F = CHEAP + ["killer"]
merged = lambda s: s
climb_first = lambda s: np.where(clim, 1e9, 0) + s
kill_top = lambda s: np.where(clim, 1e9, 0) + np.where(kill, 1e8, 0) + s
for ev in (False, True):
    tag = "+eval" if ev else ""
    fitrep("merged, killer feature" + tag, F, ev, merged)
    fitrep("climbers first, killer feature" + tag, F, ev, climb_first)
    fitrep("climbers first, killers top" + tag, CHEAP, ev, kill_top)
