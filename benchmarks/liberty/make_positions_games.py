"""Midgame positions from Liberty match games (current gods: new Apollo and Hermes), every 3rd ply."""
import json, random, sys, glob
sys.path.insert(0, r"C:\Users\rafae\PycharmProjects\santoriniMediator")
from game.board import Board, MOVE_CLASSES
out, rng = [], random.Random(1)
files = glob.glob(r"C:\santorini\worktrees\liberty\tuning\spsa\runs\rr_liberty_*\games.jsonl")
seen = set()
for f in files:
    for line in open(f):
        g = json.loads(line)
        b = Board(g["position"])
        for i, mt in enumerate(g["moves"][:-1]):
            god = b.gods[i % 2]
            if i >= 2 and i % 3 == 0:
                pos = b.position_to_text()
                if pos not in seen:
                    seen.add(pos); out.append((int(b.gods[0].value), int(b.gods[1].value), i, pos))
            b.make_move(MOVE_CLASSES[god].from_text(mt))
rng.shuffle(out)
print(len(out), "positions from", len(files), "runs", file=sys.stderr)
for g0, g1, ply, pos in out[: int(sys.argv[1]) if len(sys.argv) > 1 else 600]:
    print(f"{g0} {g1} {ply} {pos}")
