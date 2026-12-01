"""Midgame positions from Solar-vs-Dusk node-match games (every 3rd ply after the opening)."""
import ast, json, random, sys, glob
sys.path.insert(0, r"C:\Users\rafae\PycharmProjects\santoriniMediator")
from game.board import Board
from game import move as M

CLS = {0: M.ApolloMove, 1: M.ArtemisMove, 2: M.AthenaMove, 3: M.AtlasMove, 4: M.DemeterMove,
       5: M.HephaestusMove, 6: M.HermesMove, 7: M.MinotaurMove, 8: M.PanMove, 9: M.PrometheusMove}
out, rng = [], random.Random(1)
for f in glob.glob(r"C:\Users\rafae\PycharmProjects\santoriniMediator\logs\nodematch\Solar_vs_Dusk*.jsonl"):
    for line in open(f):
        g = json.loads(line)
        gods = g["gods"] if isinstance(g["gods"], list) else ast.literal_eval(g["gods"])
        moves = g["moves"] if isinstance(g["moves"], list) else ast.literal_eval(g["moves"])
        b = Board(g["position"])
        for i, mt in enumerate(moves[:-1]):
            if i >= 2 and i % 3 == 0:
                out.append((tuple(gods), i, b.position_to_text()))
            b.make_move(CLS[gods[i % 2]].from_text(mt))
rng.shuffle(out)
out = out[: int(sys.argv[1]) if len(sys.argv) > 1 else 600]
for gods, ply, pos in out:
    print(f"{gods[0]} {gods[1]} {ply} {pos}")
