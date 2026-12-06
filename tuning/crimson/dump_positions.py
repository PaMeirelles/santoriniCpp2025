"""Writes every non-terminal position of the given games with the game result from Gray's view:
lines "<position> <1|0> <game index>". Usage: python dump_positions.py OUT.txt GAMES.jsonl... (mediator on path)."""
import json, sys
from pathlib import Path
sys.path.insert(0, "C:/Users/rafae/PycharmProjects/santoriniMediator")
from game.board import Board, MOVE_CLASSES

out = []
game = 0
for f in sys.argv[2:]:
    for line in Path(f).read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        rec = json.loads(line)
        if rec.get("result") not in (1, -1):
            continue
        gray_won = 1 if rec["result"] == 1 else 0
        board = Board(rec["position"])
        out.append(f"{board.position_to_text()} {gray_won} {game}")
        for text in rec["moves"][:-1]:
            god = board.gods[0] if board.turn == 1 else board.gods[1]
            board.make_move(MOVE_CLASSES[god].from_text(text))
            out.append(f"{board.position_to_text()} {gray_won} {game}")
        game += 1
Path(sys.argv[1]).write_text("\n".join(out) + "\n")
print(len(out), "positions")
