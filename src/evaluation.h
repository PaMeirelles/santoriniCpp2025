#pragma once

#include <vector>
#include <array>
#include <algorithm>
#include <cmath> // Required for std::pow
#include <string>
#include <utility>
#include <cstdio>
#include "board.h"
#include "constants.h"

namespace Santorini {

// --- Power Score Helper Function (Unchanged) ---
inline double power_score(const int count, const double multiplier, const double power) {
    if (count == 0 || multiplier == 0.0) {
        return 0.0;
    }
    return multiplier * std::pow(count, power);
}

// --- Constants (Unchanged) ---
const std::array POS_GAPS = {
    0, 1, 2, 1, 0,
    1, 2, 3, 2, 1,
    2, 3, 4, 3, 2,
    1, 2, 3, 2, 1,
    0, 1, 2, 1, 0
};

// Side-to-move bonus. Runtime value so "setoption name TEMPO value N" can change it (Cube SPSA).
inline int TEMPO = 25;

// Gambit: how a side's two worker scores combine. Per side, score = (1+lambda)*stronger +
// (1-lambda)*weaker. lambda 0 is the plain sum (Kimura); positive makes the best worker matter
// most, negative rewards two good workers. Separate values for the side to move and the
// waiting side; "setoption name wc_lambda" sets both. Paladini 16.0.0 Gambit uses 0.15 for both
// (round robin over 0-0.4, then +9 Elo [+2, +16] vs Kimura over 2400 start pairs).
inline double WC_LAMBDA_STM = 0.15;
inline double WC_LAMBDA_OPP = 0.15;

// Fraction of a favorable exchange to credit, from 0 to 100 percent.
#ifndef FURY_APOLLO_SWAP_PERCENT
#define FURY_APOLLO_SWAP_PERCENT 75   // Laber 18.0.1 release; 18.0.0 was 50
#endif
inline int APOLLO_SWAP_STM = FURY_APOLLO_SWAP_PERCENT;
inline int APOLLO_SWAP_WAITING = FURY_APOLLO_SWAP_PERCENT;

// Fury: Pan-only term for the squares a Pan worker can win on by dropping: empty, non-dome
// neighbours at least two levels below it (for a worker on h2, the adjacent ground squares).
// Adds pan_drop_mult * count^pan_drop_power to a Pan worker's score. mult 0 = Gambit 16.0.0.
// Fury default 200 / 1.15 (round robin 0/100/150/200 on Pan starts: +113 Elo [+68, +158] vs Gambit in Pan games).
inline double PAN_DROP_MULT = 200.0;
inline double PAN_DROP_POWER = 1.15;
inline std::array<double, 9> make_pan_drop_table() {
    std::array<double, 9> t{};
    for (int c = 0; c < 9; ++c) t[c] = power_score(c, PAN_DROP_MULT, PAN_DROP_POWER);
    return t;
}
inline std::array<double, 9> PAN_DROP_TABLE = make_pan_drop_table();
inline void rebuild_pan_drop_table() { PAN_DROP_TABLE = make_pan_drop_table(); }

// Crimson: a worker whose only reachable neighbours (non-dome, at most one level up) are held by
// enemy workers is "semi-trapped": the enemies are part of its wall and can often seal it. Its
// score is multiplied by semi_trap_factor (1 = Fury 17.0.0; 0 = scored like a trapped worker).
// An enemy the worker could move into (Apollo swap, Minotaur push) is not part of the wall.
// Split by how easily the wall closes: semi_trap_factor_up when every blocking enemy stands one
// level up (it steps away and builds there, leaving h+2), semi_trap_factor_level when some
// blocking enemy stands level or below. A Hephaestus enemy on the same level counts as one up
// below height 2 (his second build on the vacated square makes it h+2; it cannot be a dome).
// An Atlas enemy counts as one up at any height (he domes the square he leaves).
// "semi_trap_factor" sets both.
#ifdef SEMI_TRAP_DEFAULT_OFF                    // Laber 18.0.1 target: no semi-trap discount
inline double SEMI_TRAP_FACTOR_UP = 1.0;
inline double SEMI_TRAP_FACTOR_LEVEL = 1.0;
#else                                           // Fiesta 19.0.0 release: flat 0.5 for both wall types
inline double SEMI_TRAP_FACTOR_UP = 0.5;
inline double SEMI_TRAP_FACTOR_LEVEL = 0.5;
#endif
// Nice: Athena's climbs. A climb square is an empty, non-dome neighbour exactly one level above an
// Athena worker (a step to h1 or h2; a step to h3 is a win and already in nh2), counted per worker.
// Her side gets athena_climb_first_* for the first climb square and athena_climb_more_* for each
// further one; *_stm when Athena is to move, *_wait when she is waiting. Per-square bonus: first =
// more ("athena_climb_stm" / "_wait" set both, "athena_climb" all four); can-climb flag: more = 0.
// athena_ban: points for the side to move while Athena's ban is up (she just climbed, so it cannot
// move up this turn). All 0 = Wit 20.4.1 (Fiesta 19.0.0 eval).
inline double ATHENA_CLIMB_FIRST_STM = 50.0, ATHENA_CLIMB_FIRST_WAIT = 50.0;   // Paladini 21.0.0 Widowmaker: 50 per climb square
inline double ATHENA_CLIMB_MORE_STM = 50.0, ATHENA_CLIMB_MORE_WAIT = 50.0;     // (athena_climb 0 = Wit 20.4.1)
inline double ATHENA_BAN = 0.0;

#ifdef CRIMSON_COUNT
struct SemiTrapCounter {
    long long workers = 0, trapped = 0, semi = 0;
    ~SemiTrapCounter() {
        std::fprintf(stderr, "crimson_count workers %lld trapped %lld semi %lld\n", workers, trapped, semi);
    }
};
inline SemiTrapCounter SEMI_TRAP_COUNT;
#endif

// --- Parameters Struct (Unchanged) ---
struct Parameters {
    std::vector<int> posScore;
    std::vector<int> heightScore;

    // Height-specific support parameters
    double sh0_mult, sh0_power, nh0_mult, nh0_power, nn0_mult, nn0_power; // h=0
    double sh1_mult, sh1_power, nh1_mult, nh1_power, ph1_mult, ph1_power, nn1_mult, nn1_power; // h=1
    double sh2_mult, sh2_power, nh2_mult, nh2_power, ph2_mult, ph2_power; // h=2

    int centrality_gap, h2_gap;

    Parameters(int centrality_gap, int h2_gap,
               // Height 0 params
               double sh0_m, double sh0_p, double nh0_m, double nh0_p, double nn0_m, double nn0_p,
               // Height 1 params
               double sh1_m, double sh1_p, double nh1_m, double nh1_p, double ph1_m, double ph1_p, double nn1_m, double nn1_p,
               // Height 2 params
               double sh2_m, double sh2_p, double nh2_m, double nh2_p, double ph2_m, double ph2_p)
        : sh0_mult(sh0_m), sh0_power(sh0_p), nh0_mult(nh0_m), nh0_power(nh0_p), nn0_mult(nn0_m), nn0_power(nn0_p),
          sh1_mult(sh1_m), sh1_power(sh1_p), nh1_mult(nh1_m), nh1_power(nh1_p), ph1_mult(ph1_m), ph1_power(ph1_p), nn1_mult(nn1_m), nn1_power(nn1_p),
          sh2_mult(sh2_m), sh2_power(sh2_p), nh2_mult(nh2_m), nh2_power(nh2_p), ph2_mult(ph2_m), ph2_power(ph2_p),
          centrality_gap(centrality_gap), h2_gap(h2_gap) {
        rebuild_scores();
    }

    void rebuild_scores() {
        posScore.resize(25);
        for (int i = 0; i < 25; ++i) {
            posScore[i] = centrality_gap * POS_GAPS[i];
        }
        heightScore = {0, 100, h2_gap + 100, h2_gap + 50};
    }
};

// --- Global Parameters Instance ---
// Not const: "setoption" (set_eval_param below) changes it at runtime for SPSA tuning. With no
// setoption the values are Kimura 15.0.1's; with wc_lambda 0 every search is the same as Kimura.
inline Parameters PARAMS(
    /*centrality_gap=*/50,      //
    /*h2_gap=*/375,            //
    // Height 0
    /*sh0_mult=*/30.0,         //
    /*sh0_power=*/-0.2,        //
    /*nh0_mult=*/45.0,         //
    /*nh0_power=*/0.8,         //
    /*nn0_mult=*/55.0,         //
    /*nn0_power=*/1.15,        //
    // Height 1
    /*sh1_mult=*/50.0,         //
    /*sh1_power=*/0.3,         //
    /*nh1_mult=*/180.0,        //
    /*nh1_power=*/0.75,        //
    /*ph1_mult=*/55.0,         //
    /*ph1_power=*/-0.35,       //
    /*nn1_mult=*/55.0,         //
    /*nn1_power=*/0.05,        //
    // Height 2
    /*sh2_mult=*/210.0,        //
    /*sh2_power=*/0.55,        //
    /*nh2_mult=*/445.0,        //
    /*nh2_power=*/1.15,        //
    /*ph2_mult=*/-15.0,        //
    /*ph2_power=*/0.95         //
);

using SupportTable = std::array<double, 9>;

inline SupportTable make_support_table(double multiplier, double exponent) {
    SupportTable table{};
    for (int count = 0; count < static_cast<int>(table.size()); ++count) {
        table[count] = power_score(count, multiplier, exponent);
    }
    return table;
}

struct SupportTables {
    SupportTable same_height_0, next_height_0, two_above_0;
    SupportTable same_height_1, next_height_1, below_1, two_above_1;
    SupportTable same_height_2, next_height_2, below_2;
};

inline SupportTables make_support_tables(const Parameters& PARAMS) {
    return {
    make_support_table(PARAMS.sh0_mult, PARAMS.sh0_power),
    make_support_table(PARAMS.nh0_mult, PARAMS.nh0_power),
    make_support_table(PARAMS.nn0_mult, PARAMS.nn0_power),
    make_support_table(PARAMS.sh1_mult, PARAMS.sh1_power),
    make_support_table(PARAMS.nh1_mult, PARAMS.nh1_power),
    make_support_table(PARAMS.ph1_mult, PARAMS.ph1_power),
    make_support_table(PARAMS.nn1_mult, PARAMS.nn1_power),
    make_support_table(PARAMS.sh2_mult, PARAMS.sh2_power),
    make_support_table(PARAMS.nh2_mult, PARAMS.nh2_power),
    make_support_table(PARAMS.ph2_mult, PARAMS.ph2_power),
    };
}

// Tables for PARAMS; set_eval_param rebuilds them.
inline SupportTables DEFAULT_SUPPORT = make_support_tables(PARAMS);

// Eval parameter names accepted by "setoption name <NAME> value <V>".
inline const std::array<std::pair<const char*, double Parameters::*>, 20> EVAL_DOUBLE_PARAMS = {{
    {"sh0_mult", &Parameters::sh0_mult}, {"sh0_power", &Parameters::sh0_power},
    {"nh0_mult", &Parameters::nh0_mult}, {"nh0_power", &Parameters::nh0_power},
    {"nn0_mult", &Parameters::nn0_mult}, {"nn0_power", &Parameters::nn0_power},
    {"sh1_mult", &Parameters::sh1_mult}, {"sh1_power", &Parameters::sh1_power},
    {"nh1_mult", &Parameters::nh1_mult}, {"nh1_power", &Parameters::nh1_power},
    {"ph1_mult", &Parameters::ph1_mult}, {"ph1_power", &Parameters::ph1_power},
    {"nn1_mult", &Parameters::nn1_mult}, {"nn1_power", &Parameters::nn1_power},
    {"sh2_mult", &Parameters::sh2_mult}, {"sh2_power", &Parameters::sh2_power},
    {"nh2_mult", &Parameters::nh2_mult}, {"nh2_power", &Parameters::nh2_power},
    {"ph2_mult", &Parameters::ph2_mult}, {"ph2_power", &Parameters::ph2_power},
}};

// Sets one eval parameter of PARAMS (or TEMPO) and rebuilds the derived tables. Integer
// parameters (TEMPO, centrality_gap, h2_gap) are rounded. Returns false for an unknown name.
inline bool set_eval_param(const std::string& name, double value) {
    if (name == "apollo_swap_stm" || name == "apollo_swap_waiting") {
        if (!std::isfinite(value) || value < 0.0 || value > 100.0) return false;
        (name == "apollo_swap_stm" ? APOLLO_SWAP_STM : APOLLO_SWAP_WAITING) =
            static_cast<int>(std::lround(value));
        return true;
    }
    const int rounded = static_cast<int>(std::lround(value));
    if (name == "TEMPO") {
        TEMPO = rounded;
        return true;
    }
    if (name == "wc_lambda_stm" || name == "wc_lambda") WC_LAMBDA_STM = value;
    if (name == "wc_lambda_opp" || name == "wc_lambda") WC_LAMBDA_OPP = value;
    if (name.rfind("wc_lambda", 0) == 0) return name == "wc_lambda" || name == "wc_lambda_stm" || name == "wc_lambda_opp";
    if (name == "pan_drop_mult" || name == "pan_drop_power") {
        (name == "pan_drop_mult" ? PAN_DROP_MULT : PAN_DROP_POWER) = value;
        rebuild_pan_drop_table();
        return true;
    }
    if (name == "semi_trap_factor" || name == "semi_trap_factor_up") SEMI_TRAP_FACTOR_UP = value;
    if (name == "semi_trap_factor" || name == "semi_trap_factor_level") SEMI_TRAP_FACTOR_LEVEL = value;
    if (name.rfind("athena_", 0) == 0) {
        const bool all = name == "athena_climb";
        const bool stm = all || name == "athena_climb_stm", wait = all || name == "athena_climb_wait";
        bool known = all || stm || wait;
        if (stm || name == "athena_climb_first_stm") { ATHENA_CLIMB_FIRST_STM = value; known = true; }
        if (stm || name == "athena_climb_more_stm") { ATHENA_CLIMB_MORE_STM = value; known = true; }
        if (wait || name == "athena_climb_first_wait") { ATHENA_CLIMB_FIRST_WAIT = value; known = true; }
        if (wait || name == "athena_climb_more_wait") { ATHENA_CLIMB_MORE_WAIT = value; known = true; }
        if (name == "athena_ban") { ATHENA_BAN = value; known = true; }
        return known;
    }
    if (name.rfind("semi_trap_factor", 0) == 0) {
        return name == "semi_trap_factor" || name == "semi_trap_factor_up" || name == "semi_trap_factor_level";
    }
    if (name == "centrality_gap") {
        PARAMS.centrality_gap = rounded;
    } else if (name == "h2_gap") {
        PARAMS.h2_gap = rounded;
    } else {
        bool found = false;
        for (const auto& [param_name, member] : EVAL_DOUBLE_PARAMS) {
            if (name == param_name) {
                PARAMS.*member = value;
                found = true;
                break;
            }
        }
        if (!found) return false;
    }
    PARAMS.rebuild_scores();
    DEFAULT_SUPPORT = make_support_tables(PARAMS);
    return true;
}

// "name value" lines for every eval parameter, for "evalparams".
inline std::string describe_eval_params() {
    const char newline = '\n';
    std::string out = "TEMPO " + std::to_string(TEMPO) + newline;
    out += "wc_lambda_stm " + std::to_string(WC_LAMBDA_STM) + newline;
    out += "wc_lambda_opp " + std::to_string(WC_LAMBDA_OPP) + newline;
    out += "apollo_swap_stm " + std::to_string(APOLLO_SWAP_STM) + newline;
    out += "apollo_swap_waiting " + std::to_string(APOLLO_SWAP_WAITING) + newline;
    out += "pan_drop_mult " + std::to_string(PAN_DROP_MULT) + newline;
    out += "pan_drop_power " + std::to_string(PAN_DROP_POWER) + newline;
    out += "semi_trap_factor_up " + std::to_string(SEMI_TRAP_FACTOR_UP) + newline;
    out += "semi_trap_factor_level " + std::to_string(SEMI_TRAP_FACTOR_LEVEL) + newline;
    out += "athena_climb_first_stm " + std::to_string(ATHENA_CLIMB_FIRST_STM) + newline;
    out += "athena_climb_more_stm " + std::to_string(ATHENA_CLIMB_MORE_STM) + newline;
    out += "athena_climb_first_wait " + std::to_string(ATHENA_CLIMB_FIRST_WAIT) + newline;
    out += "athena_climb_more_wait " + std::to_string(ATHENA_CLIMB_MORE_WAIT) + newline;
    out += "athena_ban " + std::to_string(ATHENA_BAN) + newline;
    out += "centrality_gap " + std::to_string(PARAMS.centrality_gap) + newline;
    out += "h2_gap " + std::to_string(PARAMS.h2_gap) + newline;
    for (const auto& [param_name, member] : EVAL_DOUBLE_PARAMS) {
        out += std::string(param_name) + " " + std::to_string(PARAMS.*member) + newline;
    }
    return out;
}

inline bool has_apollo_swap(Constants::God god) {
    return god == Constants::God::APOLLO || god == Constants::God::OLD_APOLLO;
}

inline void credit_apollo_swap(const Board& b, int apollo,
                               const std::array<int, 4>& pan_bonus,
                               std::array<int, 4>& scores) {
    const bool to_move = (b.get_turn() == 1) == (apollo == 0);
    const int percent = to_move ? APOLLO_SWAP_STM : APOLLO_SWAP_WAITING;
    if (percent == 0) return;

    const bool can_swap_up = b.get_gods()[apollo] == Constants::God::OLD_APOLLO &&
                             !(to_move && b.get_prevent_up_next_turn());
    const auto& workers = b.get_workers();
    const auto& height = b.get_blocks();
    const int first = 2 * apollo, enemy = 2 * (1 - apollo);
    int best_gap = 0, best_from = first, best_to = enemy;
    for (int from = first; from < first + 2; ++from) {
        for (int to = enemy; to < enemy + 2; ++to) {
            // Pan's drop bonus describes the current Pan worker and stays with it.
            const int gap = scores[to] - pan_bonus[to] - scores[from];
            if (gap <= 0 || gap < best_gap) continue;
            // Break equal gaps by score, so worker order and board orientation do not matter.
            if (gap == best_gap &&
                std::pair(scores[from], scores[to]) <= std::pair(scores[best_from], scores[best_to])) continue;
            const sq_i src = workers[from], dst = workers[to];
            if (height[dst] > height[src] + static_cast<int>(can_swap_up) ||
                !adj_ok(src, dst)) continue;

            // Both squares remain occupied. A legal swap needs a free build square.
            const auto& neighbors = Constants::NEIGHBOURS[dst];
            if (std::none_of(neighbors.begin(), neighbors.end(),
                             [&](sq_i square) { return b.is_free(square); })) continue;
            best_gap = gap;
            best_from = from;
            best_to = to;
        }
    }
    // One Apollo worker can swap this turn, even if several pairs qualify.
    const int credit = (percent * best_gap + 50) / 100;
    scores[best_from] += credit;
    scores[best_to] -= credit;
}

// Custom parameter sets keep the live calculation so callers can change their weights.
template <bool UseDefaultTable>
inline int score_position_impl(const Board& b, const Parameters& params) {
    const auto support_value = [](int count, const SupportTable& table, double multiplier, double exponent) {
        if constexpr (UseDefaultTable) {
            return table[count];
        } else {
            return power_score(count, multiplier, exponent);
        }
    };
    std::array<int, 4> pan_bonus{};
    std::array<int, 4> athena_climbs{};   // Nice: climb squares (to h1/h2) per Athena worker
    auto score_worker = [&](const int worker_idx) -> int {
        const sq_i square = b.get_workers()[worker_idx];
        const int height = b.get_blocks()[square];

        const int p_score = params.posScore[square];
        const int h_score = params.heightScore[height];

        int same_h = 0, next_h = 0, next_next_h = 0, prev_h = 0, drop_h = 0;

        // A worker is trapped when every neighbour is a dome or at least two levels above it.
        // Blocks never get lower, so neither kind of square can become reachable again.
        bool has_reachable_neighbor = false;
        // Crimson: reachable neighbours that are empty or hold a friendly worker (not a wall),
        // and those holding an enemy worker.
        int open_reach = 0, enemy_reach = 0, enemy_up = 0;
        const auto enemy_god = b.get_gods()[worker_idx < 2 ? 1 : 0];
        const bool enemy_heph = enemy_god == Constants::God::HEPHAESTUS;
        const bool enemy_atlas = enemy_god == Constants::God::ATLAS;
        const bool enemy_side = worker_idx >= 2;
        const auto own_god = b.get_gods()[worker_idx < 2 ? 0 : 1];
        // Whether an enemy worker on reachable square n blocks this worker: old Apollo always
        // swaps; new Apollo swaps only level or down; Minotaur pushes if the square behind is free.
        const auto enemy_blocks = [&](sq_i n, int h) {
            if (own_god == Constants::God::OLD_APOLLO) return false;
            if (own_god == Constants::God::APOLLO) return h > height;
            if (own_god == Constants::God::MINOTAUR) {
                const int r = 2 * (n / 5) - square / 5, c = 2 * (n % 5) - square % 5;
                if (r < 0 || r > 4 || c < 0 || c > 4) return true;
                return !b.is_free(static_cast<sq_i>(5 * r + c));
            }
            return true;
        };
        for (sq_i n : Constants::NEIGHBOURS[square]) {
            const int h = b.get_blocks()[n];
            if (h >= 4) continue;
            const int occupant = b.get_workers_map()[n];
            if (h <= height + 1) {
                has_reachable_neighbor = true;
                if (occupant != -1 && ((occupant >= 2) != enemy_side) && enemy_blocks(n, h)) {
                    enemy_reach++;
                    if (h == height + 1 || enemy_atlas || (enemy_heph && h == height && h <= 1)) enemy_up++;
                }
                else open_reach++;
            }
            if (occupant != -1) continue;
            if (h == height) same_h++;
            else if (h == height + 1) next_h++;
            else if (h == height - 1) prev_h++;
            else if (h == height + 2) next_next_h++;
            if (h <= height - 2) drop_h++;
        }

#ifdef CRIMSON_COUNT
        SEMI_TRAP_COUNT.workers++;
        if (!has_reachable_neighbor) SEMI_TRAP_COUNT.trapped++;
#endif
        if (!has_reachable_neighbor) return 0;
        if (height <= 1 && own_god == Constants::God::ATHENA) athena_climbs[worker_idx] = next_h;
        const bool semi_trapped = open_reach == 0 && enemy_reach > 0;
#ifdef CRIMSON_COUNT
        if (semi_trapped) SEMI_TRAP_COUNT.semi++;
#endif

        // Calculate support score using height-specific parameters
        double support = 0.0;
        if (height == 0) {
            support += support_value(same_h, DEFAULT_SUPPORT.same_height_0, params.sh0_mult, params.sh0_power);
            support += support_value(next_h, DEFAULT_SUPPORT.next_height_0, params.nh0_mult, params.nh0_power);
            support += support_value(next_next_h, DEFAULT_SUPPORT.two_above_0, params.nn0_mult, params.nn0_power);
        } else if (height == 1) {
            support += support_value(same_h, DEFAULT_SUPPORT.same_height_1, params.sh1_mult, params.sh1_power);
            support += support_value(next_h, DEFAULT_SUPPORT.next_height_1, params.nh1_mult, params.nh1_power);
            support += support_value(prev_h, DEFAULT_SUPPORT.below_1, params.ph1_mult, params.ph1_power);
            support += support_value(next_next_h, DEFAULT_SUPPORT.two_above_1, params.nn1_mult, params.nn1_power);
        } else if (height == 2) {
            support += support_value(same_h, DEFAULT_SUPPORT.same_height_2, params.sh2_mult, params.sh2_power);
            support += support_value(next_h, DEFAULT_SUPPORT.next_height_2, params.nh2_mult, params.nh2_power);
            support += support_value(prev_h, DEFAULT_SUPPORT.below_2, params.ph2_mult, params.ph2_power);
        }

        if (PAN_DROP_MULT != 0.0 && drop_h > 0 &&
            b.get_gods()[worker_idx < 2 ? 0 : 1] == Constants::God::PAN) {
            const int base_support = static_cast<int>(support);
            support += PAN_DROP_TABLE[drop_h];
            pan_bonus[worker_idx] = static_cast<int>(support) - base_support;
        }

        const int total = p_score + h_score + static_cast<int>(support);
        if (semi_trapped) {
            const double factor = enemy_up == enemy_reach ? SEMI_TRAP_FACTOR_UP : SEMI_TRAP_FACTOR_LEVEL;
            if (factor != 1.0) return static_cast<int>(std::lround(factor * total));
        }
        return total;
    };

    // Gray (workers 0, 1) is to move when turn == 1.
    const auto combine = [](int a, int b, double lambda) -> int {
        if (lambda == 0.0) return a + b;
        const int strong = std::max(a, b), weak = std::min(a, b);
        return static_cast<int>(std::lround((1.0 + lambda) * strong + (1.0 - lambda) * weak));
    };
    const bool gray_to_move = b.get_turn() == 1;
    std::array<int, 4> scores{score_worker(0), score_worker(1), score_worker(2), score_worker(3)};
    const int moving = gray_to_move ? 0 : 1;
    // With Apollo on both sides, only credit the player who gets the first chance to swap.
    if (has_apollo_swap(b.get_gods()[moving])) {
        credit_apollo_swap(b, moving, pan_bonus, scores);
    } else if (has_apollo_swap(b.get_gods()[1 - moving])) {
        credit_apollo_swap(b, 1 - moving, pan_bonus, scores);
    }
    const int p1_score = combine(scores[0], scores[1], gray_to_move ? WC_LAMBDA_STM : WC_LAMBDA_OPP);
    int p2_score = combine(scores[2], scores[3], gray_to_move ? WC_LAMBDA_OPP : WC_LAMBDA_STM);
    int p1_bonus = 0;
    for (int side = 0; side < 2; ++side) {
        const int climbs = athena_climbs[2 * side] + athena_climbs[2 * side + 1];
        if (climbs == 0) continue;
        const bool to_move = gray_to_move == (side == 0);
        const double first = to_move ? ATHENA_CLIMB_FIRST_STM : ATHENA_CLIMB_FIRST_WAIT;
        const double more = to_move ? ATHENA_CLIMB_MORE_STM : ATHENA_CLIMB_MORE_WAIT;
        const int bonus = static_cast<int>(std::lround(first + (climbs - 1) * more));
        if (side == 0) p1_bonus += bonus; else p2_score += bonus;
    }

    // The side to move gets the tempo bonus (score is from Gray's view). Blitz 11.0.2 gave
    // +50 to Gray only; a symmetric 25 keeps the same average bonus without the parity flip.
    const int tempo_score = (b.get_turn() == 1) ? TEMPO : -TEMPO;

    // Nice: Athena's ban is on the side to move whenever the flag is up.
    if (ATHENA_BAN != 0.0 && b.get_prevent_up_next_turn()) {
        const int ban = static_cast<int>(std::lround(ATHENA_BAN));
        if (gray_to_move) p1_bonus += ban; else p2_score += ban;
    }
    return p1_score + p1_bonus - p2_score + tempo_score;
}

inline int score_position(const Board& b, const Parameters& params = PARAMS) {
    if (&params == &PARAMS) {
        return score_position_impl<true>(b, params);
    }
    return score_position_impl<false>(b, params);
}

} // namespace Santorini
