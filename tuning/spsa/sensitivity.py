"""Offline sensitivity of Cube's best move to each eval parameter (sets SPSA's c per parameter).

Samples mid-game positions from node-match JSONL games, searches each one with "go maxnodes N"
(a fresh engine process per position, as in a game), once with the default eval and once per
(parameter, delta) with that one parameter moved by +delta and -delta. Reports how often the
best move differs from the default and the mean absolute score change.

Run with the mediator's venv:

    .../santoriniMediator/.venv/Scripts/python.exe tuning/spsa/sensitivity.py
        --games a.jsonl [b.jsonl ...] --deltas tuning/spsa/sens_deltas.json --out sens.json
"""
from __future__ import annotations

import argparse
import concurrent.futures as cf
import json
import random
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
DEFAULT_MEDIATOR = Path("C:/Users/rafae/PycharmProjects/santoriniMediator")


def sample_positions(game_files: list[str], every: int, max_positions: int, seed: int) -> list[str]:
    from game.board import Board, MOVE_CLASSES
    out = []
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
                    out.append(board.position_to_text())
    out = sorted(set(out))
    random.Random(seed).shuffle(out)
    return out[:max_positions]


def search(engine: str, position: str, nodes: int, setoptions: dict[str, float]) -> tuple[str, int | None]:
    cmds = [f"setoption name {n} value {v}" for n, v in setoptions.items()]
    cmds += [f"position {position}", f"go maxnodes {nodes} score", "quit"]
    out = subprocess.run([engine], input="\n".join(cmds) + "\n", capture_output=True, text=True).stdout
    best, score = None, None
    for line in out.splitlines():
        if line.startswith("bestmove"):
            best = line.split()[1]
        elif line.startswith("info score"):
            score = int(line.split()[2])
    return best, score


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--games", nargs="+", required=True)
    ap.add_argument("--deltas", required=True, help='JSON {"name": {"default": v, "deltas": [d1, d2]}}')
    ap.add_argument("--engine", default=str(REPO / "build" / "cube.exe"))
    ap.add_argument("--nodes", type=int, default=50_000)
    ap.add_argument("--every", type=int, default=4, help="take every Nth ply")
    ap.add_argument("--positions", type=int, default=400)
    ap.add_argument("--workers", type=int, default=12)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--mediator", default=str(DEFAULT_MEDIATOR))
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    sys.path.insert(0, args.mediator)

    spec = json.loads(Path(args.deltas).read_text(encoding="utf-8"))
    positions = sample_positions(args.games, args.every, args.positions, args.seed)
    print(f"{len(positions)} positions, {args.nodes} nodes each", flush=True)

    variants = [("default", 0.0, {})]
    for name, s in spec.items():
        for d in s["deltas"]:
            for sign in (1, -1):
                variants.append((name, sign * d, {name: s["default"] + sign * d}))

    with cf.ThreadPoolExecutor(max_workers=args.workers) as pool:
        jobs = {(vi, pi): pool.submit(search, args.engine, pos, args.nodes, v[2])
                for vi, v in enumerate(variants) for pi, pos in enumerate(positions)}
        res = {key: f.result() for key, f in jobs.items()}

    base = [res[(0, pi)] for pi in range(len(positions))]
    rows = []
    for vi, (name, delta, _) in enumerate(variants[1:], start=1):
        changed = dscore = n = 0
        for pi in range(len(positions)):
            best, score = res[(vi, pi)]
            changed += best != base[pi][0]
            if score is not None and base[pi][1] is not None and abs(score) < 5000 and abs(base[pi][1]) < 5000:
                dscore += abs(score - base[pi][1])
                n += 1
        rows.append({"param": name, "delta": delta, "move_changed": changed / len(positions),
                     "mean_abs_score_change": dscore / n if n else None})

    Path(args.out).write_text(json.dumps({"nodes": args.nodes, "positions": len(positions), "rows": rows}, indent=1))
    print(f"{'param':16} {'delta':>9} {'moves changed':>14} {'|d score|':>10}")
    for r in rows:
        ms = r["mean_abs_score_change"]
        print(f"{r['param']:16} {r['delta']:+9.3f} {100 * r['move_changed']:13.1f}% {ms if ms is None else round(ms, 1):>10}")


if __name__ == "__main__":
    main()
