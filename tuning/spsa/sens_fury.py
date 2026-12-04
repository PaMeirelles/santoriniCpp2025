"""Fury: offline sensitivity of the best move to the Pan drop term (pan_drop_mult * count^pan_drop_power).

Positions where Pan plays are sampled from node-match JSONL games. Each is searched with the
default eval (mult 0 = Gambit 16.0.0) and once per (mult, power) grid point (a fresh engine per
search, as in sensitivity.py). Checks run alongside:
  identity - default fury.exe vs paladini16_gambit.exe on the first N Pan positions (must match);
  control  - the largest |mult| on positions without Pan (must change nothing).
"Live" = a Pan worker on h2 already has an empty ground neighbour at the root (a drop square).

    .../santoriniMediator/.venv/Scripts/python.exe tuning/spsa/sens_fury.py --games g.jsonl
        --positions 600 --workers 4 --out runs/sens_fury.json
"""
from __future__ import annotations

import argparse
import concurrent.futures as cf
import json
import random
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from sensitivity import DEFAULT_MEDIATOR, REPO, search  # noqa: E402

PAN = "8"
NEIGH = [[n for n in range(25) if n != s and abs(n // 5 - s // 5) <= 1 and abs(n % 5 - s % 5) <= 1]
         for s in range(25)]


def sample_all(game_files: list[str], every: int) -> list[str]:
    from game.board import Board, MOVE_CLASSES
    out = set()
    for f in game_files:
        for line in Path(f).read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            rec = json.loads(line)
            board = Board(rec["position"])
            for ply, text in enumerate(rec["moves"][:-1], start=1):   # skip the winning move
                god = board.gods[0] if board.turn == 1 else board.gods[1]
                board.make_move(MOVE_CLASSES[god].from_text(text))
                if ply % every == 0:
                    out.add(board.position_to_text())
    return sorted(out)


def drop_squares(position: str) -> int:
    """Max drop-square count over Pan workers at the root (0 if the term is idle there)."""
    from game.board import Board
    b = Board(position)
    best = 0
    for side in (0, 1):
        if position[51 + side] != PAN:
            continue
        for w in b.workers[2 * side: 2 * side + 2]:
            h = b.blocks[w]
            c = sum(1 for n in NEIGH[w] if n not in b.workers and b.blocks[n] < 4 and b.blocks[n] <= h - 2)
            best = max(best, c)
    return best


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--games", nargs="+", required=True)
    ap.add_argument("--engine", default=str(REPO / "build" / "fury.exe"))
    ap.add_argument("--gambit", default="C:/santorini/worktrees/gambit/build/paladini16_gambit.exe")
    ap.add_argument("--mults", type=float, nargs="+", default=[-200, -100, -50, 50, 100, 200, 400])
    ap.add_argument("--powers", type=float, nargs="+", default=[0.5, 1.0, 1.5])
    ap.add_argument("--nodes", type=int, default=50_000)
    ap.add_argument("--every", type=int, default=4)
    ap.add_argument("--positions", type=int, default=600)
    ap.add_argument("--identity", type=int, default=100)
    ap.add_argument("--control", type=int, default=50)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--mediator", default=str(DEFAULT_MEDIATOR))
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    sys.path.insert(0, args.mediator)

    pool_pos = sample_all(args.games, args.every)
    random.Random(args.seed).shuffle(pool_pos)
    pan = [p for p in pool_pos if PAN in (p[51], p[52])][:args.positions]
    controls = [p for p in pool_pos if PAN not in (p[51], p[52])][:args.control]
    live = {p: drop_squares(p) for p in pan}
    n_live = sum(v > 0 for v in live.values())
    print(f"{len(pool_pos)} sampled; {len(pan)} Pan positions ({n_live} live at root), "
          f"{len(controls)} control, {args.nodes} nodes, {args.workers} workers", flush=True)

    grid = [(m, pw) for pw in args.powers for m in args.mults]
    big = max(args.mults, key=abs)
    jobs: dict[tuple, tuple] = {}
    for p in pan + controls:
        jobs[("base", p)] = (args.engine, p, {})
    for p in pan[:args.identity]:
        jobs[("gambit", p)] = (args.gambit, p, {})
    for m, pw in grid:
        for p in pan:
            jobs[(m, pw, p)] = (args.engine, p, {"pan_drop_mult": m, "pan_drop_power": pw})
    for p in controls:
        jobs[("control", p)] = (args.engine, p, {"pan_drop_mult": big, "pan_drop_power": 1.0})
    print(f"{len(jobs)} searches", flush=True)

    t0 = time.time()
    res = {}
    with cf.ThreadPoolExecutor(max_workers=args.workers) as pool:
        futs = {pool.submit(search, e, p, args.nodes, o): k for k, (e, p, o) in jobs.items()}
        for i, f in enumerate(cf.as_completed(futs), 1):
            res[futs[f]] = f.result()
            if i % 1000 == 0:
                print(f"  {i}/{len(jobs)} ({(time.time() - t0) / 60:.1f} min)", flush=True)

    ident = sum(res[("gambit", p)] != res[("base", p)] for p in pan[:args.identity])
    ctrl = sum(res[("control", p)] != res[("base", p)] for p in controls)
    print(f"identity: {ident} of {min(args.identity, len(pan))} differ from Gambit (must be 0)")
    print(f"control: {ctrl} of {len(controls)} non-Pan searches differ (must be 0)")

    rows = []
    for m, pw in grid:
        ch_all = ch_live = 0
        ds = []
        for p in pan:
            best, score = res[(m, pw, p)]
            bbest, bscore = res[("base", p)]
            c = best != bbest
            ch_all += c
            ch_live += c and live[p] > 0
            if score is not None and bscore is not None and abs(score) < 5000 and abs(bscore) < 5000:
                ds.append(abs(score - bscore))
        rows.append({"mult": m, "power": pw, "move_changed": ch_all / len(pan),
                     "move_changed_live": ch_live / n_live if n_live else None,
                     "mean_abs_score_change": sum(ds) / len(ds) if ds else None})
    Path(args.out).write_text(json.dumps({"nodes": args.nodes, "positions": len(pan), "live": n_live,
                                          "identity_diffs": ident, "control_diffs": ctrl,
                                          "rows": rows}, indent=1))
    for key, title in (("move_changed", "all Pan positions"), ("move_changed_live", "live positions")):
        print(f"\nmoves changed (%), {title}")
        print(f"{'power':>6}" + "".join(f"{m:>8g}" for m in args.mults))
        for pw in args.powers:
            vals = [next(r[key] for r in rows if r["mult"] == m and r["power"] == pw) for m in args.mults]
            print(f"{pw:6g}" + "".join(f"{100 * v:8.1f}" if v is not None else f"{'-':>8}" for v in vals))
    print("\nmean |score change| (cp), all Pan positions")
    print(f"{'power':>6}" + "".join(f"{m:>8g}" for m in args.mults))
    for pw in args.powers:
        vals = [next(r["mean_abs_score_change"] for r in rows if r["mult"] == m and r["power"] == pw)
                for m in args.mults]
        print(f"{pw:6g}" + "".join(f"{v:8.1f}" for v in vals))


if __name__ == "__main__":
    main()
