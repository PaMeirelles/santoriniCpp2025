"""Fury: sensitivity around a centre setting (default nh2's 445 / 1.15) on Pan positions, with
search cost. For each setting: share of best moves that differ from the centre, mean |score
change|, and mean aspiration re-searches and completed depth per search (fixed node budget,
so re-searches cost depth). "mult 0" (Gambit) is included for reference.

    .../santoriniMediator/.venv/Scripts/python.exe tuning/spsa/sens_fury2.py --games g.jsonl
        --positions 1000 --workers 4 --out runs/sens_fury2.json
"""
from __future__ import annotations

import argparse
import concurrent.futures as cf
import json
import random
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from sens_fury import PAN, REPO, DEFAULT_MEDIATOR, drop_squares, sample_all  # noqa: E402


def search(engine: str, position: str, nodes: int, opts: dict) -> dict:
    cmds = [f"setoption name {n} value {v}" for n, v in opts.items()]
    cmds += [f"position {position}", f"go maxnodes {nodes} score instab searchdepth", "quit"]
    out = subprocess.run([engine], input="\n".join(cmds) + "\n", capture_output=True, text=True).stdout
    r = {"best": None, "score": None, "retries": None, "depth": None}
    for line in out.splitlines():
        t = line.split()
        if line.startswith("bestmove"):
            r["best"] = t[1]
        elif line.startswith("info score"):
            r["score"] = int(t[2])
        elif line.startswith("info aspflips"):
            r["retries"] = int(t[4])
        elif line.startswith("info searchdepth"):
            r["depth"] = int(t[2])
    return r


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--games", nargs="+", required=True)
    ap.add_argument("--engine", default=str(REPO / "build" / "fury.exe"))
    ap.add_argument("--mult", type=float, default=445)
    ap.add_argument("--power", type=float, default=1.15)
    ap.add_argument("--mult-deltas", type=float, nargs="+", default=[45, 90, 180])
    ap.add_argument("--power-deltas", type=float, nargs="+", default=[0.25, 0.5])
    ap.add_argument("--nodes", type=int, default=50_000)
    ap.add_argument("--every", type=int, default=4)
    ap.add_argument("--positions", type=int, default=1000)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--mediator", default=str(DEFAULT_MEDIATOR))
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    sys.path.insert(0, args.mediator)

    pool_pos = sample_all(args.games, args.every)
    random.Random(args.seed).shuffle(pool_pos)
    pan = [p for p in pool_pos if PAN in (p[51], p[52])][:args.positions]
    live = {p: drop_squares(p) > 0 for p in pan}

    settings = {"centre": (args.mult, args.power), "mult 0 (Gambit)": (0.0, args.power)}
    for d in args.mult_deltas:
        settings[f"mult {args.mult - d:g}"] = (args.mult - d, args.power)
        settings[f"mult {args.mult + d:g}"] = (args.mult + d, args.power)
    for d in args.power_deltas:
        settings[f"power {args.power - d:g}"] = (args.mult, args.power - d)
        settings[f"power {args.power + d:g}"] = (args.mult, args.power + d)
    jobs = {(name, p): (p, {"pan_drop_mult": m, "pan_drop_power": pw})
            for name, (m, pw) in settings.items() for p in pan}
    print(f"{len(pan)} Pan positions ({sum(live.values())} live at root), {len(settings)} settings, "
          f"{len(jobs)} searches, {args.nodes} nodes, {args.workers} workers", flush=True)

    t0 = time.time()
    res = {}
    with cf.ThreadPoolExecutor(max_workers=args.workers) as pool:
        futs = {pool.submit(search, args.engine, p, args.nodes, o): k for k, (p, o) in jobs.items()}
        for i, f in enumerate(cf.as_completed(futs), 1):
            res[futs[f]] = f.result()
            if i % 2000 == 0:
                print(f"  {i}/{len(jobs)} ({(time.time() - t0) / 60:.1f} min)", flush=True)

    rows = []
    for name, (m, pw) in settings.items():
        ch = sum(res[(name, p)]["best"] != res[("centre", p)]["best"] for p in pan)
        ds = [abs(res[(name, p)]["score"] - res[("centre", p)]["score"]) for p in pan
              if res[(name, p)]["score"] is not None and res[("centre", p)]["score"] is not None
              and abs(res[(name, p)]["score"]) < 5000 and abs(res[("centre", p)]["score"]) < 5000]
        rt = [res[(name, p)]["retries"] for p in pan if res[(name, p)]["retries"] is not None]
        dp = [res[(name, p)]["depth"] for p in pan if res[(name, p)]["depth"] is not None]
        rows.append({"setting": name, "mult": m, "power": pw, "move_changed": ch / len(pan),
                     "mean_abs_score_change": sum(ds) / len(ds) if ds else None,
                     "mean_retries": sum(rt) / len(rt), "mean_depth": sum(dp) / len(dp)})
    Path(args.out).write_text(json.dumps({"nodes": args.nodes, "positions": len(pan), "rows": rows}, indent=1))
    print(f"\n{'setting':18}{'moves chg %':>12}{'|dscore|':>10}{'retries':>9}{'depth':>7}")
    for r in rows:
        print(f"{r['setting']:18}{100 * r['move_changed']:12.1f}{r['mean_abs_score_change'] or 0:10.1f}"
              f"{r['mean_retries']:9.2f}{r['mean_depth']:7.2f}")


if __name__ == "__main__":
    main()
