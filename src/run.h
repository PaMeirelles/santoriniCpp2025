#include <iostream>
#include <string>
#include <vector>
#include <sstream>
#include <optional>
#include <memory>

#include "board.h"
#include "transposition_table.h"
#include "search.h"

namespace Santorini {

class SantoriniEngine {
public:
    SantoriniEngine() = default;

    void run() {
        std::string line;
        while (std::getline(std::cin, line)) {
            std::stringstream ss(line);
            std::string command;
            ss >> command;

            if (command == "isready") {
                std::cout << "readyok" << std::endl;
            } else if (command == "position") {
                std::string position_str;
                if (std::getline(ss, position_str)) {
                    position_str.erase(0, position_str.find_first_not_of(" \t\n\r"));
                    try {
                        board.emplace(position_str);
                        // Solar keeps the table across moves. The mediator starts
                        // a fresh engine process for every game.
                        std::cout << "Position set." << std::endl;
                    } catch (const std::exception& e) {
                        std::cerr << "Error setting position: " << e.what() << std::endl;
                    }
                } else {
                    std::cerr << "Error: Missing position argument." << std::endl;
                }
            } else if (command == "go") {
                if (!board) {
                    std::cout << "bestmove none" << std::endl;
                    continue;
                }

                int gtime = 1000;
                int btime = 1000;
                bool output_score = false;
                bool output_nodes = false;
                bool output_depth = false;
                bool output_total_nodes = false;
                bool output_instab = false;
                std::optional<int> depth_opt = std::nullopt; // For depth-limited search
                std::optional<std::int64_t> node_opt = std::nullopt; // go maxnodes N

                std::string token;
                while (ss >> token) {
                    if (token == "gtime") {
                        ss >> gtime;
                    } else if (token == "btime") {
                        ss >> btime;
                    } else if (token == "score") {
                        output_score = true;
                    } else if (token == "nodes") {
                        output_nodes = true;
                    } else if (token == "instab") {
                        output_instab = true;
                    } else if (token == "totalnodes") {
                        output_total_nodes = true;
                    } else if (token == "searchdepth") {
                        output_depth = true;
                    } else if (token == "maxnodes") {
                        std::int64_t n;
                        if (ss >> n && n > 0) {
                            node_opt = n;
                        }
                    } else if (token == "depth") { // New: Parse depth command
                        int d;
                        if (ss >> d) {
                            depth_opt = d;
                        }
                    }
                }

                // If depth is set, use a very large time limit. Otherwise, use game time.
                int remaining_time_ms = 1000 * 60 * 60; // 1 hour
                if (!depth_opt.has_value()) {
                    remaining_time_ms = (board->get_turn() == 1) ? gtime : btime;
                }

                // Pass the optional depth to the search function
                SearchResult result = get_best_move(*board, remaining_time_ms, tt, depth_opt, node_opt);

                if (output_score) {
                    std::cout << "info score " << result.score << std::endl;
                }
                if (output_nodes) {
                    std::cout << "info nodes " << result.nodes << std::endl;
                }

                if (output_total_nodes) {
                    std::cout << "info totalnodes " << result.total_nodes << std::endl;
                }

                if (output_instab) {
                    std::cout << "info aspflips " << result.asp_flips
                              << " aspretries " << result.asp_retries << std::endl;
                }

                if (output_depth) {
                    std::cout << "info searchdepth " << result.completed_depth
                              << " timedout " << result.timed_out << std::endl;
                }

                if (!result.best_move) {
                    std::cout << "bestmove none" << std::endl;
                } else {
                    std::cout << "bestmove " << result.best_move->to_text(*board) << std::endl;
                }

            } else if (command == "setoption") {
                // UCI form, as the mediator sends it: setoption name <NAME> value <V>.
                // Eval parameters only (Cube SPSA); unknown names are reported on stderr.
                std::string word, name, value_text;
                ss >> word >> name >> word >> value_text;
                try {
                    const double value = std::stod(value_text);
                    if (!set_search_param(name, value) && !set_eval_param(name, value)) {
                        std::cerr << "Unknown option: " << name << std::endl;
                    }
                } catch (const std::exception&) {
                    std::cerr << "Bad setoption value for " << name << ": " << value_text << std::endl;
                }
            } else if (command == "evalq") {
                // Analysis: static eval and qsearch (depth 0) from the side to move, full window.
                if (board) {
                    Board b = *board;
                    SearchInfo si(b, 0, std::chrono::high_resolution_clock::now() + std::chrono::hours(1));
                    KillerMoves k;
                    const int s = evaluate(b);
                    const int q = qsearch(si, -MATE * 100, MATE * 100, k, 0);
                    std::cout << "info static " << s << " qsearch " << q << " qnodes " << si.nodes << std::endl;
                }
            } else if (command == "evalparams") {
                std::cout << describe_eval_params() << "evalparams done" << std::endl;
            } else if (command == "quit") {
                break;
            } else if (!command.empty()) {
                std::cerr << "Unknown command: " << command << std::endl;
            }
        }
    }

private:
    std::optional<Board> board;
    TranspositionTable tt;
};

} // namespace Santorini
