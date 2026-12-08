"""Round robin of fixed parameter settings by node-budget self-play (Gambit).

Every pairing of the given settings plays start pairs (both colours on one start) from the
same position set and node budgets as spsa.py. --per-matchup starts are taken from each god
matchup (2 x 100 matchups = 200 starts by default), and every pairing plays every start, so
all settings face the same positions (pairs = starts x pairings). Starts are played in
order, every pairing finishing a start before the next begins, so a partial run is balanced.

Results: <run>/pairs.jsonl (pair scores; running again resumes) and <run>/games.jsonl, every
game in nodematch's format (moves, sha256, budget) with players labelled
<label>_<param>=<value>, for a later "play.run nodematch --import-jsonl FILE
--rename LABEL=REGISTERED_NAME" into PostgreSQL. Report with --report: per-setting Elo from
pair scores (pair won 2-0 = 1, split = 0.5), anchored at the first setting.

    .../santoriniMediator/.venv/Scripts/python.exe tuning/spsa/roundrobin.py
        --param wc_lambda --values 0 0.1 0.2 0.3 0.4 --run tuning/spsa/runs/rr3 --workers 10
"""
from __future__ import annotations

import argparse
import concurrent.futures as cf
import itertools
import json
import math
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from spsa import DEFAULT_MEDIATOR, REPO, load_starts  # noqa: E402


def play_pair_games(engine: str, start: str, pa: dict, pb: dict, budget, clock: float | None = None) -> tuple[list[int], list[dict]]:
    """Two games on one start, a as Gray then as Blue. Returns a's scores (1 win) and the games."""
    from client.controller import Controller
    from game.board import Board
    gods = Board(start).gods
    scores, games = [], []
    for a_is_gray in (True, False):
        g, b = (pa, pb) if a_is_gray else (pb, pa)
        if clock:   # timed: both sides get CLOCK seconds, no node budget
            ctrl = Controller(start, clock, clock, engine, engine, headless=True,
                              gray_engine_params=g, blue_engine_params=b)
        else:
            ctrl = Controller(start, None, None, engine, engine, headless=True,
                              gray_engine_params=g, blue_engine_params=b, node_budget=budget)
        result, moves = ctrl.run_game()
        if result is None or abs(result) == 3:
            raise RuntimeError(f"engine failure (result {result})")
        scores.append(1 if (result > 0) == a_is_gray else 0)
        games.append({"gray_params": g, "blue_params": b, "gods": [gods[0].value, gods[1].value],
                      "result": result, "moves": [m.move_to_text() for m in moves]})
    return scores, games


def report(runs: list[Path], values: list[float], only: set[str] | None = None) -> None:
    recs = [json.loads(l) for run in runs for l in (run / "pairs.jsonl").read_text(encoding="utf-8").splitlines()
            if l.strip()]
    if only is not None:   # keep starts of one position set (pooling runs made on different sets)
        recs = [r for r in recs if r["start"] in only]
    n = len(values)
    w = [[0.0] * n for _ in range(n)]   # w[i][j]: pair points of i against j
    recs = [r for r in recs if r["a"] in values and r["b"] in values]   # pooled runs may hold other values
    # Pooled runs can repeat a start for the same pairing; fixed-node games are near-deterministic,
    # so keep only the first.
    recs = list({(r["start"], r["a"], r["b"]): r for r in reversed(recs)}.values())
    for r in recs:
        i, j = values.index(r["a"]), values.index(r["b"])
        s = sum(r["scores"]) / 2        # a's pair score: 1, 0.5 or 0
        w[i][j] += s
        w[j][i] += 1 - s
    # Bradley-Terry by minorize-maximize, with a tiny prior (one drawn pair against the anchor).
    g = [1.0] * n
    for _ in range(2000):
        for i in range(n):
            num = sum(w[i][j] for j in range(n) if j != i) + 0.5
            den = sum((w[i][j] + w[j][i]) / (g[i] + g[j]) for j in range(n) if j != i) + 1 / (g[i] + g[0])
            g[i] = num / den
        g = [x / g[0] for x in g]
    elo = [400 * math.log10(x) for x in g]
    print(f"{len(recs)} pairs")
    for i, v in enumerate(values):
        games = sum(w[i][j] + w[j][i] for j in range(n) if j != i)
        pts = sum(w[i][j] for j in range(n) if j != i)
        print(f"{v:>10}: {elo[i]:+6.1f} Elo  ({pts:.1f}/{games:.0f} pair points)")
    print("head to head (row's pair points vs column):")
    for i, v in enumerate(values):
        print(f"{v:>10}: " + "  ".join(f"{w[i][j]:5.1f}/{w[i][j] + w[j][i]:<3.0f}" if j != i else "     -    " for j in range(n)))


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--param", help="one parameter, with --values")
    ap.add_argument("--values", type=float, nargs="+")
    ap.add_argument("--settings", help='JSON {"name": {"param": value, ...}, ...}: several parameters per '
                    'setting (Fury grid); names replace values in pairs.jsonl and the report')
    ap.add_argument("--config", default=str(Path(__file__).resolve().parent / "gambit1.json"),
                    help="SPSA config to take engine, positions and budget from")
    ap.add_argument("--per-matchup", type=int, default=2, help="starts per god matchup")
    ap.add_argument("--gods", default="", help="only matchups with one of these god characters (e.g. 2 = Athena)")
    ap.add_argument("--run", required=True)
    ap.add_argument("--workers", type=int, default=10)
    ap.add_argument("--seed", type=int, default=11)
    ap.add_argument("--label", default="Gambit", help="player label prefix in games.jsonl")
    ap.add_argument("--mediator", default=str(DEFAULT_MEDIATOR))
    ap.add_argument("--clock", type=float, help="seconds per side per game: timed games instead of node budgets")
    ap.add_argument("--reuse", nargs="*", default=[],
                    help="earlier runs whose (start, pairing) results count as done here (to add a value)")
    ap.add_argument("--report", nargs="*", metavar="RUN",
                    help="report instead of playing: pool --run and these runs")
    ap.add_argument("--only-set", help="with --report: count only starts in this position set")
    args = ap.parse_args()
    run = Path(args.run)
    if args.settings:
        grid = json.loads(Path(args.settings).read_text(encoding="utf-8"))
        args.values = list(grid)
        params_of = lambda v: dict(grid[v])
        args.param = "settings:" + Path(args.settings).name
    else:
        params_of = lambda v: {args.param: v}
    if args.report is not None:
        only = None
        if args.only_set:
            sys.path.insert(0, args.mediator)
            from play.run import load_position_set
            only = {p for _, p in load_position_set(args.only_set, allow_buildings=True).entries}
        report([run] + [Path(r) for r in args.report], args.values, only)
        return

    sys.path.insert(0, args.mediator)
    from play.node_match import NodeBudget, sha256
    cfg = json.loads(Path(args.config).read_text(encoding="utf-8"))
    engine = cfg["engine"] if Path(cfg["engine"]).is_absolute() else str((REPO / cfg["engine"]).resolve())
    nb = cfg["node_budget"]
    settings = {"table": nb["table"], "percentile": nb["percentile"], "scale": nb["scale"], "floor": nb["floor"]}
    table = Path(args.mediator) / "play" / "node_budgets" / nb["table"]
    budget = NodeBudget(json.loads(table.read_text()), nb["percentile"], float(nb["scale"]), int(nb["floor"]))
    exe_sha = sha256(engine)
    by_matchup: dict[str, list[str]] = {}
    for s in load_starts(cfg, args.seed):   # shuffled by seed
        if args.gods and not set(s[51:53]) & set(args.gods):
            continue
        by_matchup.setdefault(s[51:53], []).append(s)
    # Round by round (one start from every matchup, then the next), so any prefix of the run
    # covers the matchups evenly.
    starts = [by_matchup[m][i] for i in range(args.per_matchup) for m in sorted(by_matchup) if i < len(by_matchup[m])]
    pairings = list(itertools.combinations(args.values, 2))
    n_pairs = len(starts) * len(pairings)

    run.mkdir(parents=True, exist_ok=True)
    meta = {"param": args.param, "values": args.values, "seed": args.seed, "per_matchup": args.per_matchup, "gods": args.gods,
            "starts": len(starts), "sha256": exe_sha, "config": cfg, "clock": args.clock}
    if args.clock:
        settings = {"clock_s": args.clock}
    meta_path = run / "meta.json"
    if meta_path.exists():
        old = json.loads(meta_path.read_text(encoding="utf-8"))
        if any(old.get(x) != meta[x] for x in ("param", "values", "seed", "per_matchup", "sha256", "clock", "gods")):
            raise SystemExit(f"{run} was started with other settings or another exe; use another --run")
    else:
        meta_path.write_text(json.dumps(meta, indent=1), encoding="utf-8")
    log, games_log = run / "pairs.jsonl", run / "games.jsonl"
    done = {json.loads(l)["k"] for l in log.read_text(encoding="utf-8").splitlines() if l.strip()} if log.exists() else set()
    reused = set()
    for other in args.reuse:
        for line in (Path(other) / "pairs.jsonl").read_text(encoding="utf-8").splitlines():
            if line.strip():
                r = json.loads(line)
                reused.add((r["start"], frozenset((r["a"], r["b"]))))
    for k in range(1, n_pairs + 1):
        if (starts[(k - 1) // len(pairings)], frozenset(pairings[(k - 1) % len(pairings)])) in reused:
            done.add(k)   # played in a reused run; report pools that run's pairs.jsonl
    todo = [k for k in range(1, n_pairs + 1) if k not in done]
    print(f"Round robin {args.param} {args.values}: {len(pairings)} pairings, {len(starts)} starts, "
          f"{len(done)} pairs done, {len(todo)} to play, engine {engine}", flush=True)

    def label(params: dict) -> str:
        if args.settings:
            return f"{args.label}_" + next(v for v in args.values if params_of(v) == params)
        return f"{args.label}_{args.param}={params[args.param]:g}"

    def job(k: int):
        a, b = pairings[(k - 1) % len(pairings)]
        start = starts[(k - 1) // len(pairings)]
        return (k, a, b, start) + play_pair_games(engine, start, params_of(a), params_of(b), budget, args.clock)

    with log.open("a", encoding="utf-8") as sink, games_log.open("a", encoding="utf-8") as gsink, \
            cf.ThreadPoolExecutor(args.workers) as pool:
        for n, fut in enumerate(cf.as_completed([pool.submit(job, k) for k in todo]), start=1):
            try:
                k, a, b, start, scores, games = fut.result()
            except Exception as e:  # engine failure: skip, it is replayed on resume
                print(f"FAIL: {type(e).__name__}: {e}", flush=True)
                continue
            stamp = datetime.now().isoformat(timespec="seconds")
            for gm in games:   # games first: a pair in pairs.jsonl always has its games saved
                gsink.write(json.dumps({
                    "position": start, "gray": label(gm["gray_params"]), "blue": label(gm["blue_params"]),
                    "gods": gm["gods"], "result": gm["result"], "plies": len(gm["moves"]), "moves": gm["moves"],
                    "sha256": {"gray": exe_sha, "blue": exe_sha}, "node_budget": settings,
                    "workers": args.workers, "played_at": stamp,
                    "engine_params": {"gray": gm["gray_params"], "blue": gm["blue_params"]}, "pair_k": k}) + "\n")
            gsink.flush()
            sink.write(json.dumps({"k": k, "a": a, "b": b, "start": start, "scores": scores}) + "\n")
            sink.flush()
            print(f"PROGRESS {len(done) + n}/{n_pairs} pairs", flush=True)  # read by tools/lab


if __name__ == "__main__":
    main()
