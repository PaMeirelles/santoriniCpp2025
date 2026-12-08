from variants import *
GAME = {"fiesta": "0 (ladder anchor)", "mw_d4": "+11 vs fiesta", "mlist_d4": "+16 vs fiesta", "merged_d4": "+20 vs fiesta (+38 nodes run)",
        "slim2_none": "-17 vs mlist_v4 (quarter)", "slim2_shared": "+3 vs mlist_v4 (quarter)",
        "body12": "running", "body12_vac01": "running"}
test = (N["root"] % 5) == 0
for tag, m in [("all depths", cut_rel & test), ("depth >= 4", cut_rel & test & (N["d"] >= 4)), ("depth <= 3", cut_rel & test & (N["d"] <= 3)),
               ("depth >= 4, all roots (mlist out of sample)", cut_rel & (N["d"] >= 4))]:
    print(f"\n== {tag}: {m.sum()} cut-relevant nodes")
    sub = Sub(m, np.zeros((len(node), 1)))
    rows = m[nid]
    for name in ["fiesta", "mw_d4", "mlist_d4", "merged_d4", "slim2_none", "slim2_shared", "body12", "body12_vac01"]:
        k = keys[name][rows]
        f = first_cut(sub, k)
        print(f"  {name:13s} first-move cuts {100*np.mean(f==1):5.1f}%  mean first cutter {f.mean():5.2f}  median {np.median(f):3.0f}  "
              f"first cutter past the 2 LMR-protected slots {100*np.mean(f>2):5.1f}%   [games: {GAME[name]}]")
