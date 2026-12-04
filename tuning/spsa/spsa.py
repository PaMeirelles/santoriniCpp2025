"""SPSA tuning of Paladini eval parameters by node-budget self-play (Cube).

Each iteration flips every tuned parameter by +-c_k at random, giving theta+ and theta-, and
plays one start position twice (theta+ as Gray, then as Blue) under "go maxnodes" budgets, so
results do not depend on CPU load. The pair result (theta+ wins minus theta- wins, -2..2) moves
theta along the flip direction. Schedules follow Fishtest:

    c_k = c / k^gamma,  a_k = a / (A + k)^alpha,  R_k = a_k / c_k^2
    theta_i += R_k * c_k,i * result * flip_i

with c and a set from each parameter's c_end and r_end at the planned last iteration N, and
A = A_ratio * N. Both sides run the same exe; theta is sent with "setoption name X value V".

Run with the mediator's venv (it imports the mediator's referee and node budgets):

    C:/Users/rafae/PycharmProjects/santoriniMediator/.venv/Scripts/python.exe tuning/spsa/spsa.py
        --config tuning/spsa/poc5.json --run tuning/spsa/runs/poc5 --workers 12

Every finished pair is appended to <run>/pairs.jsonl, and its two games to <run>/games.jsonl in
nodematch's format (Epic): players labelled <label>_SPSA+ / <label>_SPSA- with the exact setoption
values in "engine_params", for a later "play.run nodematch --import-jsonl". Running the same command again resumes
from that file (theta and k are rebuilt from it; pairs in flight when it stopped are replayed).
"""
from __future__ import annotations

import argparse
import concurrent.futures as cf
import json
import math
import random
import sys
import threading
import time
from datetime import datetime
from dataclasses import dataclass
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
DEFAULT_MEDIATOR = Path("C:/Users/rafae/PycharmProjects/santoriniMediator")


@dataclass
class Param:
    name: str
    start: float
    c_end: float
    r_end: float
    lo: float
    hi: float


class Schedule:
    def __init__(self, params: list[Param], n_iter: int, alpha: float, gamma: float, a_ratio: float):
        self.params, self.alpha, self.gamma = params, alpha, gamma
        self.A = a_ratio * n_iter
        self.c = {p.name: p.c_end * n_iter ** gamma for p in params}
        self.a = {p.name: p.r_end * p.c_end ** 2 * (self.A + n_iter) ** alpha for p in params}

    def c_k(self, k: int) -> dict[str, float]:
        return {n: c / k ** self.gamma for n, c in self.c.items()}

    def r_k(self, k: int) -> dict[str, float]:
        ck = self.c_k(k)
        return {n: self.a[n] / (self.A + k) ** self.alpha / ck[n] ** 2 for n in self.a}


def load_config(path: Path) -> dict:
    cfg = json.loads(path.read_text(encoding="utf-8"))
    cfg["param_list"] = [Param(n, float(v["start"]), float(v["c_end"]), float(v.get("r_end", cfg.get("r_end", 0.002))),
                               float(v.get("min", -math.inf)), float(v.get("max", math.inf)))
                         for n, v in cfg["params"].items()]
    return cfg


def load_starts(cfg: dict, seed: int) -> list[str]:
    from play.run import load_position_set
    pset = load_position_set(cfg["positions"], allow_buildings=True)
    starts = []
    old = cfg.get("old_gods", "convert")
    for _, pos in pset.entries:
        gods = pos[51:53]
        if "0" in gods or "6" in gods:
            if old == "drop":
                continue
            # Old Apollo (0) / Old Hermes (6) starts become the current Apollo (A) / Hermes (H).
            gods = gods.replace("0", "A").replace("6", "H")
            pos = pos[:51] + gods + pos[53:]
        only = cfg.get("only_gods")   # Fury: keep starts where one of these gods plays
        if only and not any(g in only for g in pos[51:53]):
            continue
        starts.append(pos)
    random.Random(seed).shuffle(starts)
    return starts


def play_pair(engine: str, start: str, plus: dict, minus: dict, budget) -> tuple[list[int], list[dict]]:
    """Two games on one start; returns theta+'s score in each (1 win, 0 loss) and the games."""
    from client.controller import Controller
    from game.board import Board
    gods = Board(start).gods
    scores, games = [], []
    for plus_is_gray in (True, False):
        g, b = (plus, minus) if plus_is_gray else (minus, plus)
        ctrl = Controller(start, None, None, engine, engine, headless=True,
                          gray_engine_params=g, blue_engine_params=b, node_budget=budget)
        result, moves = ctrl.run_game()
        if result is None or abs(result) == 3:
            raise RuntimeError(f"engine failure (result {result})")
        gray_won = result > 0
        scores.append(1 if gray_won == plus_is_gray else 0)
        games.append({"plus_is_gray": plus_is_gray, "gray_params": g, "blue_params": b,
                      "gods": [gods[0].value, gods[1].value], "result": result,
                      "moves": [m.move_to_text() for m in moves]})
    return scores, games


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--config", required=True)
    ap.add_argument("--run", required=True, help="run directory (pairs.jsonl, config copy)")
    ap.add_argument("--workers", type=int, default=12, help="pairs in flight at once")
    ap.add_argument("--mediator", default=str(DEFAULT_MEDIATOR))
    ap.add_argument("--label", default="Epic", help="player label prefix in games.jsonl")
    ap.add_argument("--stop-after", type=int, help="stop after this many pairs in this session")
    args = ap.parse_args()

    sys.path.insert(0, args.mediator)
    from play.node_match import NodeBudget, sha256

    cfg_path = Path(args.config)
    cfg = load_config(cfg_path)
    params = cfg["param_list"]
    n_iter = int(cfg["iterations"])
    sched = Schedule(params, n_iter, cfg.get("alpha", 0.602), cfg.get("gamma", 0.101), cfg.get("A_ratio", 0.1))
    seed = int(cfg.get("seed", 1))
    engine = str((REPO / cfg["engine"]).resolve()) if not Path(cfg["engine"]).is_absolute() else cfg["engine"]
    nb = cfg.get("node_budget", {})
    table_path = Path(args.mediator) / "play" / "node_budgets" / nb.get("table", "blitz11-60s.json")
    budget = NodeBudget(json.loads(table_path.read_text()), nb.get("percentile", "p50"),
                        float(nb.get("scale", 1.0)), int(nb.get("floor", 50_000)))
    starts = load_starts(cfg, seed)
    exe_sha = sha256(engine)
    budget_settings = {"table": nb.get("table", "blitz11-60s.json"), "percentile": nb.get("percentile", "p50"),
                       "scale": float(nb.get("scale", 1.0)), "floor": int(nb.get("floor", 50_000))}

    run = Path(args.run)
    run.mkdir(parents=True, exist_ok=True)
    cfg_copy = run / "config.json"
    if cfg_copy.exists():
        if json.loads(cfg_copy.read_text(encoding="utf-8"))["params"] != cfg["params"]:
            raise SystemExit(f"{run} was started with other params; use another --run")
    else:
        cfg_copy.write_text(cfg_path.read_text(encoding="utf-8"), encoding="utf-8")
    log_path = run / "pairs.jsonl"

    theta = {p.name: p.start for p in params}
    done_k: set[int] = set()
    if log_path.exists():
        for line in log_path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                rec = json.loads(line)
                done_k.add(rec["k"])
                theta = rec["theta"]
    next_k = 1
    lock = threading.Lock()
    rng = random.Random(seed * 1_000_003 + len(done_k))

    def clamp(name: str, v: float) -> float:
        p = next(p for p in params if p.name == name)
        return min(max(v, p.lo), p.hi)

    def submit(pool, k: int):
        with lock:
            ck = sched.c_k(k)
            flip = {p.name: rng.choice((-1, 1)) for p in params}
            plus = {n: clamp(n, theta[n] + ck[n] * flip[n]) for n in theta}
            minus = {n: clamp(n, theta[n] - ck[n] * flip[n]) for n in theta}
        start = starts[(k - 1) % len(starts)]
        fut = pool.submit(play_pair, engine, start, plus, minus, budget)
        return fut, {"k": k, "start": start, "flip": flip, "plus": plus, "minus": minus}

    print(f"SPSA {len(params)} params, N={n_iter} pairs, {len(starts)} starts, budget {nb}, engine {engine}")
    print(f"Resuming with {len(done_k)} pairs done; theta = {theta}" if done_k else f"Start theta = {theta}")
    t0 = time.monotonic()
    played = failed = 0
    sink = log_path.open("a", encoding="utf-8")
    gsink = (run / "games.jsonl").open("a", encoding="utf-8")
    try:
        with cf.ThreadPoolExecutor(max_workers=args.workers) as pool:
            inflight = {}

            def fill():
                nonlocal next_k
                while len(inflight) < args.workers and (args.stop_after is None or played + len(inflight) < args.stop_after):
                    while next_k in done_k:
                        next_k += 1
                    if next_k > n_iter:
                        return
                    fut, meta = submit(pool, next_k)
                    inflight[fut] = meta
                    next_k += 1

            fill()
            try:
                while inflight:
                    finished, _ = cf.wait(inflight, return_when=cf.FIRST_COMPLETED)
                    for fut in finished:
                        meta = inflight.pop(fut)
                        k = meta["k"]
                        try:
                            scores, games = fut.result()
                        except Exception as e:
                            failed += 1
                            print(f"FAIL k={k} {meta['start']}: {type(e).__name__}: {e}", flush=True)
                            continue
                        stamp = datetime.now().isoformat(timespec="seconds")
                        for gm in games:   # games first: a pair in pairs.jsonl always has its games saved
                            plus_lbl, minus_lbl = f"{args.label}_SPSA+", f"{args.label}_SPSA-"
                            gsink.write(json.dumps({
                                "position": meta["start"],
                                "gray": plus_lbl if gm["plus_is_gray"] else minus_lbl,
                                "blue": minus_lbl if gm["plus_is_gray"] else plus_lbl,
                                "gods": gm["gods"], "result": gm["result"], "plies": len(gm["moves"]),
                                "moves": gm["moves"], "sha256": {"gray": exe_sha, "blue": exe_sha},
                                "node_budget": budget_settings, "workers": args.workers, "played_at": stamp,
                                "engine_params": {"gray": gm["gray_params"], "blue": gm["blue_params"]},
                                "pair_k": k}) + "\n")
                        gsink.flush()
                        result = sum(scores) - (2 - sum(scores))   # theta+ wins minus theta- wins
                        with lock:
                            ck, rk = sched.c_k(k), sched.r_k(k)
                            for n in theta:
                                theta[n] = clamp(n, theta[n] + rk[n] * ck[n] * result * meta["flip"][n])
                            rec = {**meta, "scores": scores, "result": result, "theta": dict(theta),
                                   "time": round(time.monotonic() - t0, 1)}
                        sink.write(json.dumps(rec) + "\n")
                        sink.flush()
                        done_k.add(k)
                        played += 1
                        if played % cfg.get("report_every", 50) == 0:
                            rate = 2 * played / max(time.monotonic() - t0, 1e-9) * 60
                            shown = ", ".join(f"{n}={v:.4g}" for n, v in theta.items())
                            print(f"[{len(done_k)}/{n_iter} pairs, {rate:.1f} games/min] {shown}", flush=True)
                    fill()
            except KeyboardInterrupt:
                for f in inflight:
                    f.cancel()
                pool.shutdown(wait=False, cancel_futures=True)
                raise SystemExit("Stopped; run the same command to resume.")
    finally:
        sink.close()
        gsink.close()
    print(f"Done: {played} pairs this session ({failed} failed). theta = {json.dumps(theta)}")


if __name__ == "__main__":
    main()
