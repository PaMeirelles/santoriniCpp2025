#include <chrono>
#include <cstdint>
#include <iostream>
#include <string>
#include <vector>
#include "search.h"

using namespace Santorini;
using Clock = std::chrono::high_resolution_clock;

int main(int argc, char** argv) {
    if (argc < 2) return 1;
    std::string mode = argv[1];
    std::string position;

    if (mode == "micro") {
        std::vector<Board> boards;
        while (std::cin >> position) boards.emplace_back(position);
        if (boards.empty() || argc != 3) return 1;
        const int repetitions = std::stoi(argv[2]);
        std::int64_t checksum = 0;
        const auto start = Clock::now();
        for (int i = 0; i < repetitions; ++i) {
            for (const auto& board : boards) checksum += evaluate(board);
        }
        const auto elapsed = std::chrono::duration_cast<std::chrono::nanoseconds>(Clock::now() - start);
        std::cout << boards.size() * repetitions << ' ' << elapsed.count() << ' ' << checksum << '\n';
        return 0;
    }

    if (mode == "values") {
        while (std::cin >> position) {
            Board board(position);
            KillerMoves killers;
            SearchInfo info(board, 0, Clock::time_point::max());
            const int q = qsearch(info, -100000, 100000, killers, 0);
            std::cout << evaluate(board) << ' ' << q << ' ' << info.nodes << '\n';
        }
        return 0;
    }

    if (mode == "search") {
        TranspositionTable table;
        int depth;
        while (std::cin >> depth >> position) {
            Board board(position);
            table.clear();
            const auto start = Clock::now();
            auto result = get_best_move(board, 60000, table, depth);
            const auto elapsed = std::chrono::duration_cast<std::chrono::microseconds>(Clock::now() - start);
            std::cout << result.completed_depth << ' ' << result.score << ' ' << result.nodes
                      << ' ' << elapsed.count() << ' ' << result.timed_out << ' '
                      << (result.best_move ? result.best_move->to_text(board) : "none") << std::endl;
        }
        return 0;
    }
    return 1;
}
