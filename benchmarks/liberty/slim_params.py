"""Engine setoption parameters for the slim fits (results/slim_weights.json)."""
import json, os
HERE = os.path.dirname(os.path.abspath(__file__))
W = json.load(open(os.path.join(HERE, "results", os.environ.get("LIBERTY_W", "slim_weights.json"))))

def params(tag):
    w = W[tag]
    p = {"liberty_order": 1, "liberty_merge": 1, "liberty_order_depth": 4, "liberty_w_hs": 0}
    for k, v in w.items():
        if k == "body12":                      # net body block of an h1 -> h2 climb: occupy +w, vacate -w
            p["liberty_w_occ12"] = v; p["liberty_w_vac12"] = -v
        elif k == "dc_all":
            for g in range(12): p[f"liberty_w_dc_{g}"] = v
        else:
            p[f"liberty_w_{k}"] = v
    # gods missing from the label data: new Apollo takes old Apollo's terms, new Hermes the shared distance
    if "dc_10" not in w and "dc_all" not in w:   # old label set (no new Apollo / Hermes): borrow
        for pre in ("dc_", "power_"):
            if f"liberty_w_{pre}0" in p: p[f"liberty_w_{pre}10"] = p[f"liberty_w_{pre}0"]
        if tag == "per_god":
            p["liberty_w_dc_11"] = W["shared"]["dc_all"]
    return p
