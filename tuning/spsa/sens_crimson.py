"""Crimson: probe of the semi-trapped factor (semi_trap_factor). A worker whose only reachable
neighbours (non-dome, at most one level up) hold enemy workers has its score multiplied by the
factor; 1 = Fury 17.0.0 (Apollo and Minotaur workers are exempt).

Reports, on positions sampled from Fury 60 s self-play (all gods):
  identity  - factor 1 vs the released Fury exe (best move and score must match);
  frequency - share of worker evaluations that are trapped / semi-trapped (crimson_D.exe counts);
  moves     - share of best moves that change vs factor 1 per factor, overall and on "live"
              positions (some worker semi-trapped at the root), plus |score change| and depth.

    .../santoriniMediator/.venv/Scripts/python.exe tuning/spsa/sens_crimson.py --games g.jsonl
        --random 500 --live 300 --workers 2 --out runs/sens_crimson.json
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
from sens_fury import NEIGH, REPO, DEFAULT_MEDIATOR, sample_all  # noqa: E402
from sens_fury2 import search  # noqa: E402

EXEMPT = {"0", "7", "A"}   # old Apollo, Minotaur, new Apollo


def semi_trapped(position: str) -> int:
    """Number of semi-trapped workers at the root."""
    from game.board import Board
    b = Board(position)
    count = 0
    for idx, w in enumerate(b.workers):
        side = idx // 2
        if position[51 + side] in EXEMPT:
            continue
        h = b.blocks[w]
        reach = [n for n in NEIGH[w] if b.blocks[n] < 4 and b.blocks[n] <= h + 1]
        enemies = [n for n in reach if n in b.workers and b.workers.index(n) // 2 != side]
        if reach and len(enemies) == len(reach):
            count += 1
    return count


def count_evals(engine: str, position: str, nodes: int) -> tuple[int, int, int]:
    cmds = [f"position {position}", f"go maxnodes {nodes}", "quit"]
    err = subprocess.run([engine], input="\n".join(cmds) + "\n", capture_output=True, text=True).stderr
    for line in err.splitlines():
        if line.startswith("crimson_count"):
            t = line.split()
            return int(t[2]), int(t[4]), int(t[6])
    raise RuntimeError(f"no crimson_count line: {err[-300:]}")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--games", nargs="+", required=True)
    ap.add_argument("--engine", default=str(REPO / "build" / "crimson.exe"))
    ap.add_argument("--counter", default=str(REPO / "build" / "crimson_D.exe"))
    ap.add_argument("--fury", default="C:/santorini/worktrees/fury/build/paladini17_fury.exe")
    ap.add_argument("--factors", type=float, nargs="+", default=[0.75, 0.5, 0.25, 0.0])
    ap.add_argument("--nodes", type=int, default=50_000)
    ap.add_argument("--every", type=int, default=4)
    ap.add_argument("--random", type=int, default=500)
    ap.add_argument("--live", type=int, default=300)
    ap.add_argument("--workers", type=int, default=2)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--mediator", default=str(DEFAULT_MEDIATOR))
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    sys.path.insert(0, args.mediator)

    pool_pos = sample_all(args.games, args.every)
    random.Random(args.seed).shuffle(pool_pos)
    rand = pool_pos[:args.random]
    live = [p for p in pool_pos[args.random:] if semi_trapped(p)][:args.live]
    live_rand = sum(1 for p in rand if semi_trapped(p))
    positions = rand + live
    print(f"{len(pool_pos)} sampled positions; random {len(rand)} ({live_rand} live), "
          f"extra live {len(live)}", flush=True)

    jobs = {("fury", p): (args.fury, p, {}) for p in rand}
    for f in [1.0] + args.factors:
        for p in positions:
            jobs[(f, p)] = (args.engine, p, {"semi_trap_factor": f})
    t0 = time.time()
    res, counts = {}, []
    with cf.ThreadPoolExecutor(max_workers=args.workers) as ex:
        futs = {ex.submit(search, e, p, args.nodes, o): k for k, (e, p, o) in jobs.items()}
        cfuts = [ex.submit(count_evals, args.counter, p, args.nodes) for p in rand]
        for i, fu in enumerate(cf.as_completed(futs), 1):
            res[futs[fu]] = fu.result()
            if i % 500 == 0:
                print(f"  {i}/{len(jobs)} ({(time.time() - t0) / 60:.1f} min)", flush=True)
        counts = [c.result() for c in cfuts]

    ident = sum(res[("fury", p)]["best"] == res[(1.0, p)]["best"] and
                res[("fury", p)]["score"] == res[(1.0, p)]["score"] for p in rand)
    workers = sum(c[0] for c in counts)
    trapped = sum(c[1] for c in counts)
    semi = sum(c[2] for c in counts)
    print(f"\nidentity factor 1 vs Fury: {ident}/{len(rand)}")
    print(f"worker evaluations in search (random set): trapped {100 * trapped / workers:.2f}%, "
          f"semi-trapped {100 * semi / workers:.2f}%; positions with any semi-trapped eval "
          f"{100 * sum(c[2] > 0 for c in counts) / len(counts):.0f}%")

    def summary(f: float, subset: list[str]) -> dict:
        ch = sum(res[(f, p)]["best"] != res[(1.0, p)]["best"] for p in subset)
        ds = [abs(res[(f, p)]["score"] - res[(1.0, p)]["score"]) for p in subset
              if abs(res[(f, p)]["score"]) < 5000 and abs(res[(1.0, p)]["score"]) < 5000]
        dp = [res[(f, p)]["depth"] for p in subset if res[(f, p)]["depth"] is not None]
        return {"move_changed": ch / len(subset), "mean_abs_score_change": sum(ds) / max(1, len(ds)),
                "mean_depth": sum(dp) / max(1, len(dp))}

    rows = []
    base_depth = summary(1.0, rand)["mean_depth"]
    print(f"factor 1 depth {base_depth:.2f}")
    for f in args.factors:
        r, lv = summary(f, rand), summary(f, live)
        rows.append({"factor": f, "random": r, "live": lv})
        print(f"factor {f:4g}: random moves changed {100 * r['move_changed']:5.1f}% "
              f"(|score| {r['mean_abs_score_change']:6.1f}, depth {r['mean_depth']:.2f}); "
              f"live {100 * lv['move_changed']:5.1f}% (|score| {lv['mean_abs_score_change']:6.1f})")
    Path(args.out).write_text(json.dumps({
        "nodes": args.nodes, "random": len(rand), "random_live": live_rand, "live": len(live),
        "identity": ident, "evals": {"workers": workers, "trapped": trapped, "semi": semi},
        "rows": rows}, indent=1))


if __name__ == "__main__":
    main()
