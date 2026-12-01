#include "moves.h"
#include "board.h" // It is now safe to include board.h here

#include <queue>

namespace Santorini::Moves {
    /**
     * @brief Finds the shortest path for a Hermes move, considering the board state.
     *
     * Uses Breadth-First Search (BFS) to find a shortest sequence of squares on the
     * same height level, avoiding occupied squares.
     */
    std::vector<sq_i> find_hermes_path(sq_i from, sq_i to, const Santorini::Board& board) {
        if (from == to) {
            return {};
        }

        const int8_t start_height = board.get_blocks()[from];
        std::queue<std::vector<sq_i>> q;
        q.push({from});

        std::vector<bool> visited(25, false);
        visited[from] = true;

        while (!q.empty()) {
            std::vector<sq_i> path = q.front();
            q.pop();
            sq_i current = path.back();

            if (current == to) {
                path.erase(path.begin()); // Remove the 'from' square
                return path;
            }

            // Explore neighbors
            for (sq_i neighbor : Constants::NEIGHBOURS[current]) {
                // THE FIX: Check board state (free, same height)
                if (!visited[neighbor] && board.is_free(neighbor) && board.get_blocks()[neighbor] == start_height) {
                    visited[neighbor] = true;
                    std::vector<sq_i> new_path = path;
                    new_path.push_back(neighbor);
                    q.push(new_path);
                }
            }
        }
        return {}; // Path not found
    }

    // --- Move::to_text Implementation ---
    std::string Move::to_text(const Santorini::Board& board) const {
        std::string text = square_to_text(from_sq);

        switch (god) {
            case Constants::God::ARTEMIS: {
                std::optional<sq_i> intermediate;
                if (!board.artemis_path(from_sq, to_sq, intermediate)) return "none";
                if (intermediate) text += square_to_text(*intermediate);
                text += square_to_text(to_sq);
                text += square_to_text(build_sq);
                break;
            }

            case Constants::God::OLD_HERMES: {
                auto blocks = board.get_blocks();
                if (!adj_ok(from_sq, to_sq) || blocks[to_sq] - blocks[from_sq] > 1) {
                    std::vector<sq_i> path = find_hermes_path(from_sq, to_sq, board);
                    for (const auto step: path) {
                        text += square_to_text(step);
                    }
                    text += square_to_text(build_sq);
                }
                else {
                    text += square_to_text(to_sq);
                    text += square_to_text(build_sq);
                }
                break;
            }

            // Destinations only: "f t b", or "f1 t1 f2 t2 b" when the other worker also walks.
            case Constants::God::HERMES: {
                text += square_to_text(to_sq);
                if (from2 >= 0) {
                    text += square_to_text(from2);
                    text += square_to_text(to2);
                }
                text += square_to_text(build_sq);
                break;
            }

            case Constants::God::DEMETER:
            case Constants::God::HEPHAESTUS:
            case Constants::God::PROMETHEUS:
                text += square_to_text(to_sq);
                text += square_to_text(build_sq);
                if (extra_build_sq) {
                    text += square_to_text(*extra_build_sq);
                }
                break;

            case Constants::God::ATLAS:
                text += square_to_text(to_sq);
                text += square_to_text(build_sq);
                if (dome) {
                    text += 'D';
                }
                break;

            default: // Handles Apollo, Minotaur, Pan, Athena, etc.
                text += square_to_text(to_sq);
                text += square_to_text(build_sq);
                break;
        }
        return text;
    }

} // namespace Santorini::Moves

