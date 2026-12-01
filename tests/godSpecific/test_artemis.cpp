#include "gtest/gtest.h"
#include "../test_helpers.h"
#include "../../src/board.h"
#include "../../src/constants.h"
#include "../../src/moves.h"
#include <algorithm>
#include <vector>
#include <optional>

namespace Santorini {

    TEST(ArtemisTests, cannot_move_back_to_where_you_started) {
        /**
         * Artemis gets up to two moves, but cannot return to the original square.
         */
        // Gray=Artemis, Blue=Artemis (Blue god doesn't matter for this test)
        Board board = create_board(std::nullopt, {0, 10}, {23, 24}, 1, Constants::God::ARTEMIS, Constants::God::ARTEMIS);

        // Attempt from 0->1->0. The 'to_sq' is 0, 'mid_sq' is 1, 'from_sq' is 0.
        // In ArtemisMove constructor: from_sq, to_sq, build_sq, optional<mid_sq>
        Moves::Move move(0, 0, 5, Constants::God::ARTEMIS);
        EXPECT_FALSE(is_move_in_generated_list(board, move));
    }

    TEST(ArtemisTests, can_move_only_once_if_she_wants) {
        /**
         * Artemis can either make a single move or a double move.
         * So from 0->1 with mid_sq=None is also valid.
         */
        // Gray=Artemis, Blue=Artemis (Blue god doesn't matter for this test)
        Board board = create_board(std::nullopt, {0, 10}, {23, 24}, 1, Constants::God::ARTEMIS, Constants::God::ARTEMIS);

        // Single step from 0->6, build at 5. No mid_sq provided.
        // In ArtemisMove constructor: from_sq, to_sq, build_sq
        Moves::Move move(0, 6, 5, Constants::God::ARTEMIS);
        EXPECT_TRUE(is_move_in_generated_list(board, move));
    }

    TEST(ArtemisTests, to_text_chooses_valid_path) {
        // This position has a Gray worker on b2. Artemis's to_text() for a move from c3 to b1
        // should not choose b2 as the intermediate square.
        Board board = Board("0N1N0N0N0N1N1G0N0N0N0B0N0G0N0N0N0N0N0N0N0N1N0B0N0N0100");
        using namespace Santorini::Moves;

        // Manually create the move from c3 to b1.
        sq_i from = text_to_square("c3");
        sq_i to = text_to_square("b1");
        sq_i build = text_to_square("a1");
        Moves::Move artemis_move(from, to, build, Constants::God::ARTEMIS);


        // Generate the text representation of the move.
        std::string move_text = artemis_move.to_text(board);
        EXPECT_NE(move_text, "c3b2b1a1") << "to_text should not choose an occupied square (b2) for the path";
    }

    TEST(ArtemisTests, to_text_chooses_valid_path_respecting_height) {
        // In this position, a move from a3 to c3 has two geometric intermediate squares: b3 and b4.
        // However, moving a3(h=0) -> b4(h=2) is an illegal climb.
        // The to_text function must choose the valid path via b3(h=0).
        Board board("0N0N0N1N0N0N1G1N0B0N0B0N2N0N1N1N2N0N0G0N0N0N0N0N0N1010");
        using namespace Santorini::Moves;

        // Manually create the move from a3 to c3, building at d3.
        sq_i from = text_to_square("a3");
        sq_i to = text_to_square("b4");
        sq_i build = text_to_square("c3");
        Moves::Move artemis_move(from, to, build, Constants::God::ARTEMIS);

        // Generate the text representation of the move.
        std::string move_text = artemis_move.to_text(board);

        // Assert that the illegal path via b4 was not chosen.
        EXPECT_NE(move_text, "a3b4c3") << "to_text should not choose an intermediate square that is too high to climb to.";

    }
    TEST(ArtemisTests, cached_move_rejects_route_that_climbs_under_athena) {
        Board board("0N0N0B1N0N0N2N2G4N0N4N4N3N4N0N4N1G0N4N0B0N0N1N1N0N1211");
        using Moves::text_to_square;
        Moves::Move move(text_to_square("e4"), text_to_square("c4"),
                         text_to_square("c3"), Constants::God::ARTEMIS);
        EXPECT_FALSE(is_move_in_generated_list(board, move));
        EXPECT_FALSE(board.is_valid_move(move));
    }

    TEST(ArtemisTests, to_text_uses_a_nonascending_route_under_athena) {
        Board board("0N1N1N1N0N0N0N2B1N0N2G1N1B0G3N3N0N0N0N0N0N0N0N0N0N0121");
        using Moves::text_to_square;
        Moves::Move move(text_to_square("d3"), text_to_square("e1"),
                         text_to_square("e2"), Constants::God::ARTEMIS);
        EXPECT_TRUE(is_move_in_generated_list(board, move));
        EXPECT_TRUE(board.is_valid_move(move));
        EXPECT_EQ(move.to_text(board), "d3e2e1e2");
    }

} // namespace Santorini
namespace Santorini {

    // Squares: a1 = 0, b1 = 1, c1 = 2. Gray Artemis on a1 (h3), b1 is h2, c1 is h3.
    static Board climb_back_board(bool athena_flag) {
        std::array<sq_i, 25> heights{};
        heights[0] = 3;
        heights[1] = 2;
        heights[2] = 3;
        Board board = create_board(heights, {0, 20}, {23, 24}, 1, Constants::God::ARTEMIS, Constants::God::ATHENA);
        if (athena_flag) {
            std::string text = board.to_text();
            text[53] = '1';
            board = Board(text);
        }
        return board;
    }

    TEST(ArtemisTests, stepping_down_and_back_up_onto_another_h3_wins) {
        Board board = climb_back_board(false);
        const auto climbers = board.generate_climber_moves();
        const auto win = std::find_if(climbers.begin(), climbers.end(), [](const Moves::Move& m) {
            return m.from_sq == 0 && m.to_sq == 2 && m.winning;
        });
        ASSERT_NE(win, climbers.end());
        // The same destination is not also offered as a quiet, non-winning move.
        const auto quiet = board.generate_quiet_moves();
        EXPECT_TRUE(std::none_of(quiet.begin(), quiet.end(), [](const Moves::Move& m) {
            return m.from_sq == 0 && m.to_sq == 2;
        }));
        EXPECT_EQ(win->to_text(board), "a1b1c1" + Moves::square_to_text(win->build_sq));
        board.make_move(*win);
        EXPECT_EQ(board.check_state(), 1);
    }

    TEST(ArtemisTests, athena_blocks_climbing_back_onto_h3) {
        Board board = climb_back_board(true);
        for (const auto& m : board.generate_moves()) {
            EXPECT_FALSE(m.from_sq == 0 && m.to_sq == 2 && m.winning);
        }
    }

    TEST(ArtemisTests, sideways_between_h3_without_a_step_down_does_not_win) {
        std::array<sq_i, 25> heights{};
        heights[0] = 3;
        heights[1] = 3;
        Board board = create_board(heights, {0, 20}, {23, 24}, 1, Constants::God::ARTEMIS, Constants::God::ATHENA);
        for (const auto& m : board.generate_moves()) {
            EXPECT_FALSE(m.from_sq == 0 && m.to_sq == 1 && m.winning);
        }
    }
}
