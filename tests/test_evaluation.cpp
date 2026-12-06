#include "gtest/gtest.h"
#include "test_helpers.h"
#include "../src/evaluation.h"
#include "../src/board.h"
#include "../src/constants.h"

namespace Santorini {

// ############################################################################
// # Test Evaluation Logic
// ############################################################################

TEST(TestEvaluation, HeightAdvantage) {
    // Board 1: Gray worker at height 0
    std::array<sq_i, 25> blocks1{};
    blocks1.fill(0);
    Board b1 = create_board(blocks1, {0, 10});
    int score1 = score_position(b1);

    // Board 2: Same position, but gray worker is now at height 2
    std::array<sq_i, 25> blocks2{};
    blocks2.fill(0);
    blocks2[0] = 2;
    Board b2 = create_board(blocks2, {0, 10});
    int score2 = score_position(b2);

    // A worker on a higher block should have a better score.
    EXPECT_GT(score2, score1);
}

TEST(TestEvaluation, CentralityAdvantage) {
    // Board 1: Gray worker on the edge (square 0)
    Board b1 = create_board(std::nullopt, {0, 10});
    int score1 = score_position(b1);

    // Board 2: Same position, but gray worker is in the center (square 12)
    Board b2 = create_board(std::nullopt, {12, 10});
    int score2 = score_position(b2);

    // A worker in the center is generally better than one on the edge.
    EXPECT_GT(score2, score1);
}

TEST(TestEvaluation, TempoAdvantage) {
    // Board 1: Gray's turn
    Board b1 = create_board();
    int score1 = score_position(b1);

    // Board 2: Same position, but it's Blue's turn
    Board b2 = create_board(std::nullopt, {0, 10}, {23, 24}, -1);
    int score2 = score_position(b2);

    // The score should be higher when it's Gray's turn due to the tempo bonus.
    EXPECT_GT(score1, score2);
}

TEST(TestEvaluation, SupportAdvantage) {
    // Board 1: Worker at height 1, but its neighbors are all at height 0.
    // This position is high, but has poor support for climbing higher.
    std::array<sq_i, 25> blocks1{};
    blocks1.fill(0);
    blocks1[12] = 1; // Worker is in the center at height 1
    Board b1 = create_board(blocks1, {12, 10});
    int score1 = score_position(b1);

    // Board 2: Worker at height 1, and two neighbors are also at height 1.
    // This is a much better position for building and climbing.
    std::array<sq_i, 25> blocks2{};
    blocks2.fill(0);
    blocks2[12] = 1; // Worker
    blocks2[11] = 1; // Neighbor at same height
    blocks2[13] = 1; // Neighbor at same height
    Board b2 = create_board(blocks2, {12, 10});
    int score2 = score_position(b2);

    // A worker with same-level neighbors (better support) should score higher.
    EXPECT_GT(score2, score1);
}

TEST(TestEvaluation, NextHeightSupportIsGood) {
    // Board 1: Worker at height 1, surrounded by other height 1 blocks.
    std::array<sq_i, 25> blocks1{};
    blocks1.fill(1);
    Board b1 = create_board(blocks1, {12, 10});
    int score1 = score_position(b1);

    // Board 2: Worker at height 1, but surrounded by height 2 blocks (potential winning moves).
    std::array<sq_i, 25> blocks2{};
    blocks2[12] = 1; // Worker is on a level 1 block
    blocks2[13] = 2;
    blocks2[11] = 1;
    blocks2[7] = 2;
    blocks2[6] = 2;
    blocks2[8] = 2;
    blocks2[16] = 2;
    blocks2[17] = 2;
    blocks2[18] = 2;
    Board b2 = create_board(blocks2, {12, 10});
    int score2 = score_position(b2);

    // Being next to level 2 blocks is generally better than being next to level 1 blocks.
    EXPECT_GT(score2, score1);
}


TEST(TestEvaluation, WorkerSurroundedByDomesContributesZero) {
    const Board nearTrap("2N4N1B4N2G1N0N4N4N2N4N4N4N2N3N1N2N4N1B3N0N1G0N0N0N0130");
    const Board trapped("2N4N1B4N2G1N0N4N4N4N4N4N4N2N3N1N2N4N1B3N0N1G0N0N0N0130");
    const Board trappedAtGround("2N4N1B4N0G1N0N4N4N4N4N4N4N2N3N1N2N4N1B3N0N1G0N0N0N0130");

    EXPECT_EQ(score_position(trapped), -281);
    EXPECT_EQ(score_position(trapped), score_position(trappedAtGround));
    EXPECT_GT(score_position(nearTrap), score_position(trapped));
}

TEST(TestEvaluation, WorkerSurroundedByUnclimbableSquaresContributesZero) {
    // Gray on square 4 with neighbours 3 and 8 domed; square 9 decides whether it can move.
    const Board trapped("2N4N1B4N2G1N0N4N4N4N4N4N4N2N3N1N2N4N1B3N0N1G0N0N0N0130");
    const Board groundBelowLevelTwo("2N4N1B4N0G1N0N4N4N2N4N4N4N2N3N1N2N4N1B3N0N1G0N0N0N0130");
    const Board levelOneBelowLevelThree("2N4N1B4N1G1N0N4N4N3N4N4N4N2N3N1N2N4N1B3N0N1G0N0N0N0130");
    const Board levelOneBesideLevelTwo("2N4N1B4N1G1N0N4N4N2N4N4N4N2N3N1N2N4N1B3N0N1G0N0N0N0130");

    EXPECT_EQ(score_position(groundBelowLevelTwo), score_position(trapped));
    EXPECT_EQ(score_position(levelOneBelowLevelThree), score_position(trapped));
    EXPECT_GT(score_position(levelOneBesideLevelTwo), score_position(trapped));
}

TEST(TestEvaluation, DiscountContestedLevelTwoSquareAgainstApollo) {
    // Match 291487, ply 26, after Hermes plays C4-C3 and builds on D3.
    const Board apollo("3N3N0N0N0N1G0B4N0N0N0N3N2G2N1N0N3N1N2B0N0N2N0N0N0N1HA0");
    const Board artemis("3N3N0N0N0N1G0B4N0N0N0N3N2G2N1N0N3N1N2B0N0N2N0N0N0N1H10");
    EXPECT_EQ(score_position(artemis), 1357);
    EXPECT_EQ(score_position(apollo), 90);
}

TEST(TestEvaluation, ApolloSwapNeedsAFreeBuildSquare) {
    using Constants::God;
    std::array<sq_i, 25> blocks;
    blocks.fill(4);
    blocks[0] = blocks[24] = 0;
    blocks[6] = blocks[12] = 2;
    const auto evaluate_for = [&](God god) {
        return score_position(create_board(blocks, {0, 6}, {12, 24}, 1, god, God::ARTEMIS));
    };
    EXPECT_EQ(evaluate_for(God::APOLLO), evaluate_for(God::ARTEMIS));
    blocks[13] = 3;
    EXPECT_GT(evaluate_for(God::APOLLO), evaluate_for(God::ARTEMIS));
}

TEST(TestEvaluation, OnlyOldApolloMayCreditAnUnrestrictedUphillSwap) {
    using Constants::God;
    std::array<sq_i, 25> blocks{};
    blocks[12] = 1;
    const auto evaluate_for = [&](God god, bool athena_up = false) {
        return score_position(create_board(blocks, {0, 6}, {12, 24}, 1, god, God::ATHENA, athena_up));
    };
    EXPECT_EQ(evaluate_for(God::APOLLO), evaluate_for(God::ARTEMIS));
    EXPECT_EQ(evaluate_for(God::OLD_APOLLO, true), evaluate_for(God::ARTEMIS, true));
    EXPECT_GT(evaluate_for(God::OLD_APOLLO), evaluate_for(God::ARTEMIS));
}

} // namespace Santorini
