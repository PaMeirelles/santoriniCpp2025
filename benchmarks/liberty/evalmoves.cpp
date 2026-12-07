// For each position on stdin: every climber and quiet move with the static eval after it,
// from the mover's point of view: from to build extra dome from2 to2 eval. "#" ends a position.
#include <iostream>
#include <string>
#include "search.h"
using namespace Santorini;
int main() {
    std::ios_base::sync_with_stdio(false);
    std::string pos;
    while (std::cin >> pos) {
        Board b(pos);
        for (int kind = 0; kind < 2; ++kind) {
            auto ms = kind == 0 ? b.generate_climber_moves() : b.generate_quiet_moves();
            for (const auto& m : ms) {
                int e = MATE;
                if (!m.winning) { b.make_move(m); e = -evaluate(b); b.unmake_move(m); }
                std::cout << int(m.from_sq) << ' ' << int(m.to_sq) << ' ' << int(m.build_sq) << ' '
                          << (m.extra_build_sq ? int(*m.extra_build_sq) : -1) << ' ' << int(m.dome) << ' '
                          << int(m.from2) << ' ' << int(m.to2) << ' ' << e << '\n';
            }
        }
        std::cout << "#\n";
    }
}
