"""Replay complete recorded games through engines the way the mediator does, and time them.

Each engine gets one process per colour for the whole game, started fresh per game, exactly
like client/controller.py. Every turn sends `position` + `isready` to the side to move, then
`go`. The recorded moves drive the boards, so both engines see the identical sequence.

Passes:
  parity  fresh process per position, fixed depth: move/score/nodes must match the reference.
  depth   realistic depth per turn (matchup x phase p25, floor 6): total nodes to reach that
          depth (`info totalnodes`: every iteration, aspiration retry and aborted depth).
  clock   each engine keeps its own 60 s per-side clocks, charged its measured go->bestmove time.
"""

import argparse
import hashlib
import json
import random
import subprocess
import sys
import zipfile
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
from pathlib import Path
from time import perf_counter

MEDIATOR = Path("C:/Users/rafae/PycharmProjects/santoriniMediator")
SYMMETRY = Path("C:/Personal assistant/projects/santorini-game-engine/experiments/starting-position-probe")
DEPTHS = Path("C:/santorini/worktrees/eval-tune-dusk-13/tuning/eval_logloss/realistic-depths.json")
sys.path[:0] = [str(MEDIATOR), str(SYMMETRY)]
from board_symmetry import canonical_key  # noqa: E402
from client.controller import MOVE_CLASSES  # noqa: E402
from game.board import Board  # noqa: E402


class Engine:
    def __init__(self, exe):
        self.p = subprocess.Popen([str(exe)], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                  stderr=subprocess.DEVNULL, text=True, bufsize=1, cwd=str(exe.parent))

    def search(self, position, go):
        self.p.stdin.write(f"position {position}\nisready\n")
        self.p.stdin.flush()
        for line in self.p.stdout:
            if line.strip() == "readyok":
                break
        else:
            raise RuntimeError("engine exited during setup")
        start = perf_counter()
        self.p.stdin.write(f"go {go} nodes totalnodes score searchdepth\n")
        self.p.stdin.flush()
        r = {}
        for line in self.p.stdout:
            t = line.split()
            if t[:2] == ["info", "totalnodes"]:
                r["total"] = int(t[2])
            elif t[:2] == ["info", "nodes"]:
                r["nodes"] = int(t[2])
            elif t[:2] == ["info", "score"]:
                r["score"] = int(t[2])
            elif t[:2] == ["info", "searchdepth"]:
                r["depth"] = int(t[2])
            elif t[:1] == ["bestmove"]:
                r.update(move=t[1], ms=(perf_counter() - start) * 1000)
                return r
        raise RuntimeError("engine exited during search")

    def close(self):
        if self.p.poll() is None:
            self.p.stdin.write("quit\n")
            self.p.stdin.flush()
            self.p.wait(timeout=10)

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()


def phase(ply):
    return "1-10" if ply <= 10 else "11-20" if ply <= 20 else "21-30" if ply <= 30 else "31+"


def realistic_depth(position, ply, table, floor=6, pct="p25"):
    a, b = sorted((int(position[51]), int(position[52])))
    cell = table.get(f"{a}-{b}|{phase(ply)}")
    if cell is None:
        vals = sorted(v[pct] for k, v in table.items() if k.endswith("|" + phase(ply)))
        return max(floor, vals[len(vals) // 2])
    return max(floor, cell[pct])


def select_games(archive, n, seed):
    with zipfile.ZipFile(archive) as z:
        games = [json.loads(l) for l in z.open("matches.jsonl")]
    random.Random(seed).shuffle(games)
    plan, seen, matchups = [], set(), set()
    for g in games:
        if g["result_type"] != "N" or g["starting_position"][51:53] in matchups:
            continue
        b = Board(g["starting_position"])
        turns = []
        for ply, mv in enumerate(g["moves_text"].splitlines(), 1):
            pos = b.position_to_text()
            turns.append({"ply": ply, "side": int(b.turn != 1), "position": pos})
            b.make_move(MOVE_CLASSES[b.gods[int(b.turn != 1)]].from_text(mv))
        assert b.check_state() == (1 if g["winner_side"] else -1)
        keys = {canonical_key(t["position"]) for t in turns}
        if len(keys) != len(turns) or not seen.isdisjoint(keys):
            continue
        seen |= keys
        matchups.add(g["starting_position"][51:53])
        plan.append({"game": g["match_id"], "turns": turns})
        if len(plan) == n:
            return plan
    raise RuntimeError("not enough games")


def legal(position, side, move):
    b = Board(position)
    return b.move_is_valid(MOVE_CLASSES[b.gods[side]].from_text(move))


def replay(case, exes, mode, table, clock_ms, sink=None):
    rng = random.Random(case["game"] * 7 + (mode == "clock"))
    clocks = {e: [float(clock_ms)] * 2 for e in exes}
    out = []
    with ExitStack() as st:
        procs = {e: [st.enter_context(Engine(p)) for _ in range(2)] for e, p in exes.items()}
        for t in case["turns"]:
            order = list(exes)
            rng.shuffle(order)
            row = {"ply": t["ply"], "side": t["side"]}
            if mode == "depth":
                row["target"] = realistic_depth(t["position"], t["ply"], table)
            for e in order:
                if mode == "depth":
                    go = f"depth {row['target']}"
                else:
                    if clocks[e][t["side"]] < 10:
                        row[e] = None
                        continue
                    go = f"gtime {round(clocks[e][0])} btime {round(clocks[e][1])}"
                r = procs[e][t["side"]].search(t["position"], go)
                assert legal(t["position"], t["side"], r["move"]), (e, t, r)
                if mode == "clock":
                    clocks[e][t["side"]] -= r["ms"]
                    r["clock_after"] = clocks[e][t["side"]]
                row[e] = r
            out.append(row)
            if sink:
                sink(case["game"], row)
    return {"game": case["game"], "mode": mode, "turns": out}


def parity(plan, exes, depth, count):
    positions = [t["position"] for c in plan for t in c["turns"][2:30:7]][:count]
    rows = []
    for pos in positions:
        row = {"position": pos}
        for e, p in exes.items():
            with Engine(p) as eng:
                row[e] = eng.search(pos, f"depth {depth}")
        rows.append(row)
    return rows


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("archive", type=Path)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--exe", action="append", required=True, help="label=path (first is the reference)")
    ap.add_argument("--parity-exe", action="append", default=[], help="label=path, parity pass only")
    ap.add_argument("--games", type=int, default=12)
    ap.add_argument("--workers", type=int, default=3)
    ap.add_argument("--clock-ms", type=int, default=60000)
    ap.add_argument("--seed", type=int, default=140000)
    ap.add_argument("--passes", default="parity,depth")
    a = ap.parse_args()
    exes = {k: Path(v).resolve() for k, v in (s.split("=", 1) for s in a.exe)}
    pexes = {**{k: Path(v).resolve() for k, v in (s.split("=", 1) for s in a.parity_exe)}, **exes}
    a.out.mkdir(parents=True, exist_ok=False)
    table = json.loads(DEPTHS.read_text())
    plan = select_games(a.archive, a.games, a.seed)
    meta = {"archive": str(a.archive), "seed": a.seed, "clock_ms": a.clock_ms, "workers": a.workers,
            "sha256": {k: hashlib.sha256(p.read_bytes()).hexdigest() for k, p in pexes.items()},
            "games": [c["game"] for c in plan], "turns": sum(len(c["turns"]) for c in plan)}
    (a.out / "plan.json").write_text(json.dumps({**meta, "plan": plan}, indent=1))
    print(f"{len(plan)} games, {meta['turns']} turns", flush=True)
    passes = a.passes.split(",")
    if "parity" in passes:
        rows = parity(plan, pexes, 6, 24)
        (a.out / "parity.json").write_text(json.dumps(rows, indent=1))
        ref = next(iter(pexes))
        for e in pexes:
            same = sum(all(r[e][k] == r[ref][k] for k in ("move", "score", "nodes")) for r in rows)
            print(f"parity depth 6: {e} matches {ref} on {same}/{len(rows)}", flush=True)
    for mode in ("depth", "clock"):
        if mode not in passes:
            continue
        import threading
        lock = threading.Lock()
        turns_f = (a.out / f"{mode}-turns.jsonl").open("w")

        def sink(game, row):
            with lock:
                turns_f.write(json.dumps({"game": game, **row}) + "\n")
                turns_f.flush()

        with (a.out / f"{mode}.jsonl").open("w") as f, ThreadPoolExecutor(a.workers) as pool:
            for i, res in enumerate(pool.map(lambda c: replay(c, exes, mode, table, a.clock_ms, sink), plan), 1):
                f.write(json.dumps(res) + "\n")
                f.flush()
                print(f"{mode}: {i}/{len(plan)} games", flush=True)


if __name__ == "__main__":
    main()
