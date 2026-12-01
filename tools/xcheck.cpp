// Build: g++ -std=c++20 -O2 -Isrc tools/xcheck.cpp src/board.cpp src/moves.cpp -o xcheck.exe
// Then, from the mediator: python game/xcheck_engine.py xcheck.exe 3000 7
// Reads positions (one per line) and prints, per position:
//   POS <position> <has_any_valid_move 0/1>
//   MOVE <text> <position after the move> <climber 0/1>
//   ERR <message>     on any internal inconsistency
// Checks make/unmake restore the position and hash, the incremental hash after a move
// equals a full recomputation, and every generated move passes is_valid_move.
#include <iostream>
#include <string>
#include "board.h"
#include "moves.h"

using namespace Santorini;

int main() {
    std::string line;
    while (std::getline(std::cin, line)) {
        if (line.empty()) continue;
        if (line.back() == '\r') line.pop_back();
        Board board(line);
        const std::string before = board.to_text();
        const uint64_t hash_before = board.get_hash();
        std::cout << "POS " << before << " " << (board.player_has_any_valid_move() ? 1 : 0) << "\n";
        auto climbers = board.generate_climber_moves();
        auto quiets = board.generate_quiet_moves();
        for (int kind = 0; kind < 2; ++kind) {
            for (const auto& mv : kind == 0 ? climbers : quiets) {
                if (!board.is_valid_move(mv)) std::cout << "ERR invalid generated " << mv.to_text(board) << "\n";
                const std::string text = mv.to_text(board);
                board.make_move(mv);
                const std::string after = board.to_text();
                Board fresh(after);
                if (fresh.get_hash() != board.get_hash()) std::cout << "ERR hash after " << text << "\n";
                board.unmake_move(mv);
                if (board.to_text() != before) std::cout << "ERR unmake text " << text << "\n";
                if (board.get_hash() != hash_before) std::cout << "ERR unmake hash " << text << "\n";
                std::cout << "MOVE " << text << " " << after << " " << (kind == 0 ? 1 : 0) << "\n";
            }
        }
    }
    return 0;
}
