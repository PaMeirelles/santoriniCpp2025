#pragma once

#include <iostream>
#include <cstdint>
#include <vector>
#include <memory>
#include <chrono>
#include <limits>
#include <optional>
#include <algorithm>
#include <set>
#include <cmath>
#include <string>
#include <array>

#include "board.h"
#include "moves.h"
#include "transposition_table.h"
#include "evaluation.h"
#include "killer_moves.h"


#ifndef DUSK_NEXT_DEPTH_TENTHS
#define DUSK_NEXT_DEPTH_TENTHS 0
#endif

namespace Santorini {


// Use the correct type alias as defined in your constants/moves headers
using sq_i = int8_t;

constexpr int MATE = 10000;
constexpr int CHECK_EVERY = 4096;
constexpr int ASP_WINDOW = 50;
constexpr int MIN_DEPTH = 2;

constexpr int RFP_DEPTH = 4;
constexpr int RFP_MARGIN = 250;

constexpr int N_PROTECTED_MOVES = 2;
constexpr float LMR_FACTOR = 4;

constexpr int FUTILITY_PRUNING_MAX_DEPTH = 6;
constexpr int FUTILITY_BASE_MARGIN = -50;
constexpr int FUTILITY_DEPTH_MARGIN = 250;

constexpr int RAZOR_DEPTH = 4;
constexpr int RAZOR_MARGIN = 150;


inline int get_lmr_reduction(const int depth, const int move_index) {
    if (move_index <= N_PROTECTED_MOVES) {
        return 0;
    }
    static const auto reductions = [] {
        std::array<std::array<double, 1024>, 101> values{};
        for (int d = 1; d <= 100; ++d)
            for (int m = 3; m < 1024; ++m)
                values[d][m] = (log2(d) * log2(m)) / LMR_FACTOR;
        return values;
    }();
    auto reduction = depth > 0 && depth <= 100 && move_index < 1024
        ? reductions[depth][move_index]
        : (log2(depth) * log2(move_index)) / LMR_FACTOR;

    if (depth - reduction < MIN_DEPTH) {
        reduction = depth - MIN_DEPTH;
    }

    if (reduction < 0) return 0;

    return static_cast<int>(reduction);
}


// Null-move experiment switches (branch solar-nullmove-test).
// NULL_MODE 0 = Solar as released, 1 = no null move, 2 = no null move before ply NULL_MIN_PLY,
// 3 = no null move when the side to move has fewer than NULL_MIN_MOBILITY worker destinations.
#ifndef NULL_MODE
#define NULL_MODE 0
#endif
#ifndef NULL_MIN_PLY
#define NULL_MIN_PLY 2
#endif
#ifndef NULL_MIN_MOBILITY
#define NULL_MIN_MOBILITY 4
#endif

// Worker mobility of the side to move: the number of (worker, destination) pairs under the
// movement rules, ignoring build choices. Counting destinations rather than generated moves keeps
// the threshold comparable across gods: Demeter, Hephaestus, Atlas and Prometheus multiply the
// move list by their build options, which says nothing about zugzwang. Apollo and Minotaur may
// also move onto an opponent worker; Athena's restriction blocks moving up. Artemis/Hermes extra
// steps are not counted (their first step is what matters for being stuck).
inline int side_to_move_mobility(const Board& board) {
    const auto& workers = board.get_workers();
    const auto& wmap = board.get_workers_map();
    const auto& blocks = board.get_blocks();
    const bool p1 = board.get_turn() == 1;
    const auto god = board.get_current_god();
    const bool can_enter_opponent = god == Constants::God::OLD_APOLLO || god == Constants::God::APOLLO ||
                                    god == Constants::God::MINOTAUR;
    const int max_up = board.get_prevent_up_next_turn() ? 0 : 1;
    int count = 0;
    for (int w = p1 ? 0 : 2; w < (p1 ? 2 : 4); ++w) {
        const int from = workers[w];
        for (size_t k = 0; k < Constants::NEIGHBOURS[from].count; ++k) {
            const int to = Constants::NEIGHBOURS[from].neighbours[k];
            if (blocks[to] >= 4 || blocks[to] - blocks[from] > max_up) continue;
            const int occ = wmap[to];
            if (occ != -1) {
                const bool opponent = p1 ? occ >= 2 : occ < 2;
                if (!(opponent && can_enter_opponent)) continue;
            }
            ++count;
        }
    }
    return count;
}

inline bool null_move_allowed(const Board& board, int ply) {
#if NULL_MODE == 1
    (void)board; (void)ply;
    return false;
#elif NULL_MODE == 2
    (void)board;
    return ply >= NULL_MIN_PLY;
#elif NULL_MODE == 3
    (void)ply;
    return side_to_move_mobility(board) >= NULL_MIN_MOBILITY;
#else
    (void)board; (void)ply;
    return true;
#endif
}

inline int adaptive_null_reduction(int depth) {
    if (depth >= 8) return 3;
    if (depth >= 4) return 2;
    return 1;
}



inline bool is_mate(int score) {
    return score > (MATE - 100) || score < (-MATE + 100);
}

struct SearchResult {
    int completed_depth = 0;
    bool timed_out = false;
    int asp_flips = 0;   // depths where the root failed low and high (bounds crossed)
    int asp_retries = 0; // aspiration re-searches
    std::unique_ptr<Moves::Move> best_move = nullptr;
    int score = 0;
    std::int64_t nodes = 0;
    std::int64_t total_nodes = 0; // all iterations, retries and the aborted depth
};

struct SearchInfo {
    Board& board;
    int depth;
    std::chrono::time_point<std::chrono::high_resolution_clock> end_time;
    std::int64_t nodes = 0;
    // Node budget for this depth (go maxnodes); the default never triggers.
    std::int64_t node_limit = std::numeric_limits<std::int64_t>::max();
    bool quit = false;
    std::unique_ptr<Moves::Move> bestMove = nullptr;

    SearchInfo(Board& b, int d, std::chrono::time_point<std::chrono::high_resolution_clock> et)
        : board(b), depth(d), end_time(et) {}
};

inline int evaluate(const Board& board) {
    return score_position(board) * board.get_turn();
}

constexpr std::array<std::array<int, 4>, 4> HEIGHT_SCORING =
    {{
        {
            {0, 1, 3, 0}
        },
        {
            {-1, 0, 2, 4}
        },
        {
            {-2, -1, 0, 4}
        },
        {
            {-1, 0, 2, 0}
        }
    }};

constexpr std::array<std::array<int, 4>, 4> BLOCK_SCORING_SINGLE =
    {{
        {
            {8, -8, 0, 0}
        },
        {
            {2, 16, -16, 0}
        },
        {
            {0, 4, 32, -32}
        },
        {
            {0, 16, -16, -2}
        }
    }};

constexpr std::array<std::array<int, 4>, 4> BLOCK_SCORING_DOUBLE =
    {{
        {
            {0, 0, 0, 0}
        },
        {
            {16, -2, -16, 0}
        },
        {
            {2, 32, -2, 0}
        },
        {
            {2, 0, -4, 0}
        }
    }};

constexpr std::array<std::array<int, 4>, 4> BLOCK_SCORING_DOME =
    {{
        {
            {0, 0, 0, 0}
        },
        {
            {0, -2, -16, 0}
        },
        {
            {0, 0, -2, -32}
        },
        {
            {0, 0, -4, 0}
        }
    }};


// Liberty ordering: a fitted move score (benchmarks/liberty, oracle cut labels at depth-8 search
// nodes). on = false keeps Fiesta's score. Feature units follow benchmarks/liberty/features.py:
// hs = HEIGHT_SCORING value, block = Fiesta block score / 10, dn = double-neighbour gain / 10,
// fh/th/bh = heights before the move, nb_h = build square height after it, counts are workers.
// eval_depth > 0 adds eval_w * (static eval after the move, mover's view, clipped +-3000) / 100
// at nodes with depth >= eval_depth; it runs only once the TT move has failed or is missing.
struct OrderWeights {
    bool on = false;
    double hs = 800, block = 0, dn = 0, fh = 0, th = 0, nb_h = 0, bh = 0, dome = 0, extra = 0;
    double give_climb = 0, give_win = 0, dome_block = 0, b_near_ally = 0, b_near_enemy = 0;
    double up_steps = 0, enemy_dist = 0;
    double wall_climb_h0 = 0, wall_climb_h1 = 0, wall_threat2 = 0;   // walling enemy climbs / two-step threats
    // body blocking: the moving worker lands on (occ) or leaves free at the same height (vac) the square an
    // enemy could step up to; 12 = enemy on h1 / square h2, 01 = enemy on h0 / square h1. Swap/push moves and
    // a worker that stays put (Hermes): none.
    double occ12 = 0, vac12 = 0, occ01 = 0, vac01 = 0;
    // fix_swap: after a swap (Apollo) or push (Minotaur) the enemy-relative terms use the enemy's new square
    // (off = the old square, as in the slim/body builds).
    bool fix_swap = false;
    // builds next to an enemy that end at the enemy's own height (level) or below it (down), climbs being give_climb;
    // change over the whole move of own / enemy step count (mobility) and of own immediate climbing threats
    // (worker on h2 next to a free h3). Before-move counts come once per node (LibertyCtx), no move is played.
    double give_level = 0, give_down = 0, my_mob = 0, op_mob = 0, own_t = 0;
    // builds next to the ally (where it stands after the move) ending one above it (climb) or at its height (level)
    double ally_climb = 0, ally_level = 0;
    double ht[4][4] = {};      // height table: from height x to height (replaces hs/fh/th when those are 0)
    double dc[12] = {};        // per mover god: change in distance to the nearest enemy (to minus from)
    double power[12] = {};     // per mover god: the move uses the god's power (extra build, Atlas dome,
                               // swap/push, Artemis/old Hermes double move, Hermes second walk)
    int eval_depth = 0;
    double eval_w = 0;
    // merge: climbers and quiet moves share one ordered list (futility still skips only quiets);
    // killer > 0: killers get this bonus on top of their fitted score instead of 700000-900000.
    bool merge = false;
    double killer = 0;
    int min_depth = 1;     // fitted score only at full-width nodes with depth >= min_depth
    bool active = false;   // set per node by search(); q-search and shallow nodes keep Fiesta's score
};
// Paladini 20.4.1 Wit (release): the 20.4.0 fitted ordering ("Liberty v25", benchmarks/liberty/study/final25_opts.json)
// is the default; liberty_order 0 gives Fiesta's ordering back.
inline OrderWeights make_release_order_weights() {
    OrderWeights w;
    w.on = true; w.merge = true; w.min_depth = 4; w.fix_swap = true;
    w.hs = 0; w.dn = 107; w.give_climb = -271; w.give_win = -669; w.dome_block = 1000; w.up_steps = 99;
    w.wall_climb_h0 = 129; w.wall_climb_h1 = 259;
    w.ht[0][1] = 571; w.ht[0][2] = 1166; w.ht[1][0] = -343; w.ht[1][1] = 222; w.ht[1][2] = 807;
    w.ht[2][0] = -593; w.ht[2][1] = -148; w.ht[2][2] = 320;
    w.power[3] = -133; w.power[7] = 237; w.power[11] = -108;
    for (double& d : w.dc) d = -76;
    w.give_level = -217; w.give_down = -178; w.op_mob = -119; w.own_t = 188;
    w.ally_climb = 214; w.ally_level = 133;
    return w;
}
inline OrderWeights ORDER_W = make_release_order_weights();

// per-node counts before the move, for the mobility and threat deltas
struct LibertyCtx { int my_mob0 = 0, op_mob0 = 0, own_t0 = 0; };

inline int liberty_order_score(const Moves::Move& mv, const Board& board, int ally, int enemy_1, int enemy_2,
                               int hs, int block_score, const LibertyCtx* ctx = nullptr) {
    const auto& h = board.get_blocks();
    const auto& w = board.get_workers();
    const int fh = h[mv.from_sq], th = h[mv.to_sq], bh = h[mv.build_sq];
    const bool has_extra = mv.extra_build_sq.has_value();
    const bool double_build = has_extra && *mv.extra_build_sq == mv.build_sq;
    const int nb_h = std::min(4, mv.dome ? 4 : bh + (double_build ? 2 : 1));
    const int extra_sq = has_extra && !double_build ? *mv.extra_build_sq : -1;
    const int enemies[2] = {w[enemy_1], w[enemy_2]};
    int ea[2] = {enemies[0], enemies[1]};   // enemy squares after the move
    if (ORDER_W.fix_swap) {
        for (int k = 0; k < 2; ++k) {
            if (mv.to_sq != enemies[k]) continue;
            if (mv.god == Constants::God::APOLLO || mv.god == Constants::God::OLD_APOLLO) ea[k] = mv.from_sq;
            else if (mv.god == Constants::God::MINOTAUR) ea[k] = 2 * mv.to_sq - mv.from_sq;
        }
    }
    auto after = [&](int s) {   // height of s after the move's builds
        if (s == mv.build_sq) return nb_h;
        if (s == extra_sq) return std::min(4, h[s] + 1);
        return int(h[s]);
    };
    int give_climb = 0, give_win = 0, dome_block = 0, near_enemy = 0, enemy_dist = 4, enemy_dist_before = 4;
    const bool W_WALLS = ORDER_W.wall_climb_h0 != 0 || ORDER_W.wall_climb_h1 != 0;
    int wall_h0 = 0, wall_h1 = 0, wall_t2 = 0;
    if (ORDER_W.wall_threat2 != 0) {
        // two-step threat walled: an h3 next to a free h2 that an enemy on h1+ can step onto gets domed
        for (int s : {int(mv.build_sq), extra_sq}) {
            if (s < 0 || h[s] != 3 || after(s) != 4) continue;
            const auto& nbs = Constants::NEIGHBOURS[s];
            bool hit = false;
            for (size_t k = 0; k < nbs.count && !hit; ++k) {
                const int t = nbs.neighbours[k];
                if (h[t] != 2 || t == w[0] || t == w[1] || t == w[2] || t == w[3]) continue;
                for (int e : ea) if (adj_ok(e, t) && h[e] >= 1) { hit = true; break; }
            }
            wall_t2 += hit;
        }
    }
    for (int k = 0; k < 2; ++k) {
        const int e = ea[k];
        if (adj_ok(e, mv.build_sq)) {
            ++near_enemy;
            if (nb_h < 4 && nb_h - h[e] == 1) ++give_climb;
        }
        for (int s : {int(mv.build_sq), extra_sq}) {
            if (s < 0 || !adj_ok(e, s) || h[e] != 2) continue;
            if (after(s) == 3) ++give_win;
            else if (h[s] == 3 && after(s) == 4) ++dome_block;
        }
        if (W_WALLS) {
            for (int s : {int(mv.build_sq), extra_sq}) {
                if (s < 0 || !adj_ok(e, s)) continue;
                // an up-step taken from the enemy: the square was enemy height + 1, now 2+ above or domed
                if (h[e] == 0 && h[s] == 1 && after(s) >= 2) ++wall_h0;
                if (h[e] == 1 && h[s] == 2 && after(s) >= 3) ++wall_h1;
            }
        }
        const int dx = std::abs(e % 5 - mv.to_sq % 5), dy = std::abs(e / 5 - mv.to_sq / 5);
        enemy_dist = std::min(enemy_dist, std::max(dx, dy));
        const int fx = std::abs(enemies[k] % 5 - mv.from_sq % 5), fy = std::abs(enemies[k] / 5 - mv.from_sq / 5);
        enemy_dist_before = std::min(enemy_dist_before, std::max(fx, fy));
    }
    int occ12 = 0, vac12 = 0, occ01 = 0, vac01 = 0;
    if ((ORDER_W.occ12 != 0 || ORDER_W.vac12 != 0 || ORDER_W.occ01 != 0 || ORDER_W.vac01 != 0) &&
        mv.to_sq != enemies[0] && mv.to_sq != enemies[1] && mv.to_sq != mv.from_sq) {
        const bool fr_free = !(mv.from2 >= 0 && mv.to2 == mv.from_sq);
        const int fa = after(mv.from_sq);
        for (int e : enemies) {
            if (h[e] > 1) continue;
            if (adj_ok(e, mv.to_sq) && th == h[e] + 1) (h[e] == 1 ? occ12 : occ01) += 1;
            if (fr_free && adj_ok(e, mv.from_sq) && fa == h[e] + 1) (h[e] == 1 ? vac12 : vac01) += 1;
        }
    }
    // Hermes: the ally may walk too (from2 -> to2); use where it ends up
    const int ally_sq = (mv.from2 >= 0 && mv.from2 == w[ally]) ? int(mv.to2) : int(w[ally]);
    int up_steps = 0;
    const auto& nb = Constants::NEIGHBOURS[mv.to_sq];
    for (size_t k = 0; k < nb.count; ++k) {
        const int s = nb.neighbours[k];
        if (s == ally_sq || s == ea[0] || s == ea[1]) continue;
        const int hs2 = after(s);
        if (hs2 < 4 && hs2 - th == 1) ++up_steps;
    }
    int give_level = 0, give_down = 0;
    if (ORDER_W.give_level != 0 || ORDER_W.give_down != 0) {
        for (int s : {int(mv.build_sq), extra_sq}) {
            if (s < 0) continue;
            const int a = after(s);
            if (a >= 4) continue;
            for (int e : ea) {
                if (!adj_ok(e, s)) continue;
                if (a == h[e]) ++give_level;
                else if (a < h[e]) ++give_down;
            }
        }
    }
    int ally_climb = 0, ally_level = 0;
    if (ORDER_W.ally_climb != 0 || ORDER_W.ally_level != 0) {
        const int ha = h[ally_sq];
        for (int s : {int(mv.build_sq), extra_sq}) {
            if (s < 0 || !adj_ok(ally_sq, s)) continue;
            const int a = after(s);
            if (a >= 4) continue;
            if (a == ha + 1) ++ally_climb;
            else if (a == ha) ++ally_level;
        }
    }
    int my_mob_d = 0, op_mob_d = 0, own_t_d = 0;
    if (ctx && (ORDER_W.my_mob != 0 || ORDER_W.op_mob != 0 || ORDER_W.own_t != 0)) {
        const int to = mv.to_sq;
        auto free_after = [&](int s) { return s != to && s != ally_sq && s != ea[0] && s != ea[1]; };
        auto mob = [&](int ws) {
            int n = 0;
            const auto& nbs = Constants::NEIGHBOURS[ws];
            for (size_t k = 0; k < nbs.count; ++k) {
                const int s = nbs.neighbours[k];
                const int a = after(s);
                if (a < 4 && a - after(ws) <= 1 && free_after(s)) ++n;   // after(): Prometheus may stand on its pre-build
            }
            return n;
        };
        if (ORDER_W.my_mob != 0) my_mob_d = mob(to) + mob(ally_sq) - ctx->my_mob0;
        if (ORDER_W.op_mob != 0) op_mob_d = mob(ea[0]) + mob(ea[1]) - ctx->op_mob0;
        if (ORDER_W.own_t != 0) {
            int t = 0;
            for (int ws : {to, ally_sq}) {
                if (after(ws) != 2) continue;
                const auto& nbs = Constants::NEIGHBOURS[ws];
                for (size_t k = 0; k < nbs.count; ++k) {
                    const int s = nbs.neighbours[k];
                    if (after(s) == 3 && free_after(s)) ++t;
                }
            }
            own_t_d = t - ctx->own_t0;
        }
    }
    const double dn = Constants::DOUBLE_NEIGHBORS[mv.to_sq] - Constants::DOUBLE_NEIGHBORS[mv.from_sq];
    const int gi = static_cast<int>(mv.god);
    bool power_used = false;
    switch (mv.god) {
        case Constants::God::DEMETER: case Constants::God::HEPHAESTUS: case Constants::God::PROMETHEUS:
            power_used = has_extra; break;
        case Constants::God::ATLAS: power_used = mv.dome; break;
        case Constants::God::OLD_APOLLO: case Constants::God::APOLLO: case Constants::God::MINOTAUR:
            power_used = mv.to_sq == enemies[0] || mv.to_sq == enemies[1]; break;
        case Constants::God::ARTEMIS: case Constants::God::OLD_HERMES: power_used = !adj_ok(mv.from_sq, mv.to_sq); break;
        case Constants::God::HERMES: power_used = mv.from2 >= 0; break;
        default: break;
    }
    const auto& W = ORDER_W;
    const double s = W.hs * hs + W.block * block_score / 10.0 + W.dn * dn / 10.0 + W.fh * fh + W.th * th +
                     W.nb_h * nb_h + W.bh * bh + W.dome * mv.dome + W.extra * has_extra +
                     W.give_climb * give_climb + W.give_win * give_win + W.dome_block * dome_block +
                     W.b_near_ally * adj_ok(ally_sq, mv.build_sq) + W.b_near_enemy * near_enemy +
                     W.up_steps * up_steps + W.enemy_dist * enemy_dist +
                     W.wall_climb_h0 * wall_h0 + W.wall_climb_h1 * wall_h1 + W.wall_threat2 * wall_t2 +
                     W.ht[fh][th] + W.dc[gi] * (enemy_dist - enemy_dist_before) + W.power[gi] * power_used +
                     W.occ12 * occ12 + W.vac12 * vac12 + W.occ01 * occ01 + W.vac01 * vac01 +
                     W.give_level * give_level + W.give_down * give_down + W.my_mob * my_mob_d +
                     W.op_mob * op_mob_d + W.own_t * own_t_d +
                     W.ally_climb * ally_climb + W.ally_level * ally_level;
    return static_cast<int>(std::lround(std::clamp(s, -600000.0, 600000.0)));
}

inline void score_moves(std::vector<Moves::Move> &moves, const Board& board, const KillerMoves& k_moves, const int ply) {
    auto k1 = ply >= 0 && ply < MAX_PLY ? k_moves.killers[ply][0] : std::nullopt;
    auto k2 = ply >= 0 && ply < MAX_PLY ? k_moves.killers[ply][1] : std::nullopt;
    auto k3 = ply >= 0 && ply < MAX_PLY ? k_moves.killers[ply][2] : std::nullopt;
    auto current_god = board.get_current_god();
    LibertyCtx ctx;
    const LibertyCtx* ctxp = nullptr;
    if (ORDER_W.active && !moves.empty() && (ORDER_W.my_mob != 0 || ORDER_W.op_mob != 0 || ORDER_W.own_t != 0)) {
        const auto& h = board.get_blocks();
        const auto& w = board.get_workers();
        const int side = board.get_workers_map()[moves[0].from_sq] < 2 ? 0 : 2;
        auto free0 = [&](int s) { return s != w[0] && s != w[1] && s != w[2] && s != w[3]; };
        auto mob0 = [&](int ws) {
            int n = 0;
            const auto& nbs = Constants::NEIGHBOURS[ws];
            for (size_t k = 0; k < nbs.count; ++k) {
                const int s = nbs.neighbours[k];
                if (h[s] < 4 && h[s] - h[ws] <= 1 && free0(s)) ++n;
            }
            return n;
        };
        ctx.my_mob0 = mob0(w[side]) + mob0(w[side + 1]);
        ctx.op_mob0 = mob0(w[2 - side]) + mob0(w[3 - side]);
        for (int ws : {int(w[side]), int(w[side + 1])}) {
            if (h[ws] != 2) continue;
            const auto& nbs = Constants::NEIGHBOURS[ws];
            for (size_t k = 0; k < nbs.count; ++k) {
                const int s = nbs.neighbours[k];
                if (h[s] == 3 && free0(s)) ++ctx.own_t0;
            }
        }
        ctxp = &ctx;
    }
    for (auto& mv : moves) {
        // Pan's winning move should be scored highly, then we continue to the next move.
        if (current_god == Constants::God::PAN && board.get_blocks()[mv.from_sq] >= 2 && board.get_blocks()[mv.to_sq] == 0) {
            mv.score = 1000000;
            return;
        }
        // --- Killer Move Heuristic (unchanged) ---
        const bool fitted_killer = ORDER_W.active && ORDER_W.killer > 0;
        const bool is_killer = (k1.has_value() && *k1 == mv) || (k2.has_value() && *k2 == mv) || (k3.has_value() && *k3 == mv);
        if (fitted_killer) {
            // scored below with the fitted terms plus the killer bonus
        } else if (k1.has_value() && *k1==mv) {
            mv.score = 900000;
            continue;
        }
        if (!fitted_killer && k2.has_value() && *k2==mv) {
            mv.score = 800000;
            continue;
        }
        if (!fitted_killer && k3.has_value() && *k3==mv) {
            mv.score = 700000;
            continue;
        }

        sq_i ally, enemy_1, enemy_2;

        switch (board.get_workers_map()[mv.from_sq]) {
            case 0: ally = 1; enemy_1 = 2; enemy_2 = 3; break;
            case 1: ally = 0; enemy_1 = 2; enemy_2 = 3; break;
            case 2: ally = 3; enemy_1 = 0; enemy_2 = 1; break;
            case 3: ally = 2; enemy_1 = 0; enemy_2 = 1; break;
            default: throw std::invalid_argument("Invalid move");
        }

        // --- Block Scoring Logic (REVISED) ---
        int current_block_score = 0;
        sq_i worker_height = board.get_blocks()[mv.to_sq];

        // Helper lambda to score a single build action based on a given scoring matrix
        auto score_a_build = [&](sq_i build_sq, const auto& matrix) {
            int score = 0;
            sq_i build_loc_height = board.get_blocks()[build_sq];
            score += matrix[worker_height][build_loc_height];
            if (adj_ok(board.get_workers()[ally], build_sq)) {
                score += matrix[board.get_blocks()[board.get_workers()[ally]]][build_loc_height];
            }
            if (adj_ok(board.get_workers()[enemy_1], build_sq)) {
                score -= matrix[board.get_blocks()[board.get_workers()[enemy_1]]][build_loc_height];
            }
            if (adj_ok(board.get_workers()[enemy_2], build_sq)) {
                score -= matrix[board.get_blocks()[board.get_workers()[enemy_2]]][build_loc_height];
            }
            return score;
        };

        // If the extra build is on the same square, use the double scoring matrix for the whole action.
        if (mv.extra_build_sq.has_value() && mv.extra_build_sq.value() == mv.build_sq) {
            current_block_score = score_a_build(mv.build_sq, BLOCK_SCORING_DOUBLE);
        } else {
            if (mv.dome) {
                current_block_score = score_a_build(mv.build_sq, BLOCK_SCORING_DOME);
            }
            else {
                current_block_score = score_a_build(mv.build_sq, BLOCK_SCORING_SINGLE);
            }
            if (mv.extra_build_sq.has_value()) {
                current_block_score += score_a_build(mv.extra_build_sq.value(), BLOCK_SCORING_SINGLE);
            }
        }

        // --- Final Score Calculation ---
        const sq_i from_h = board.get_blocks()[mv.from_sq];
        const sq_i to_h = board.get_blocks()[mv.to_sq];
        if (ORDER_W.active) {
            mv.score = mv.winning ? 650000
                : liberty_order_score(mv, board, ally, enemy_1, enemy_2, HEIGHT_SCORING[from_h][to_h], current_block_score, ctxp)
                  + (fitted_killer && is_killer ? static_cast<int>(ORDER_W.killer) : 0);
            continue;
        }
        mv.score = HEIGHT_SCORING[from_h][to_h] * 800 +
            current_block_score * 10 +
            (Constants::DOUBLE_NEIGHBORS[mv.to_sq] - Constants::DOUBLE_NEIGHBORS[mv.from_sq]);
    }
}

// Liberty: node-local refutation memory. When a move fails to raise alpha, the siblings not yet
// tried that share its features are pushed down: same worker and destination (ft), same
// destination with either worker (to), same worker (from), same build square (build). Weights
// are in move-ordering score units (one HEIGHT_SCORING step is 800). All zero = Fiesta ordering.
// independent: count every searched move, failed or not (a diversity order, not a result order).
// margin: count a failure only when the move scored at most alpha - margin.
// climbers: also reorder the climber loop (the quiet loop always reorders).
struct LibertyParams {
    int ft = 0;
    int to = 0;
    int from = 0;
    int build = 0;
    int margin = 0;
    bool independent = false;
    bool climbers = true;
    bool stats = false;   // probe: remember failures without reordering, measure the premise
    bool enabled() const { return ft != 0 || to != 0 || from != 0 || build != 0; }
};
inline LibertyParams LIBERTY;

inline bool set_search_param(const std::string& name, double value) {
    const int v = static_cast<int>(std::lround(value));
    if (name == "liberty_ft") LIBERTY.ft = v;
    else if (name == "liberty_to") LIBERTY.to = v;
    else if (name == "liberty_from") LIBERTY.from = v;
    else if (name == "liberty_build") LIBERTY.build = v;
    else if (name == "liberty_margin") LIBERTY.margin = v;
    else if (name == "liberty_independent") LIBERTY.independent = v != 0;
    else if (name == "liberty_climbers") LIBERTY.climbers = v != 0;
    else if (name == "liberty_stats") LIBERTY.stats = v != 0;
    else if (name == "liberty_order") ORDER_W.on = v != 0;
    else if (name == "liberty_eval_depth") ORDER_W.eval_depth = v;
    else if (name == "liberty_eval_w") ORDER_W.eval_w = value;
    else if (name == "liberty_merge") ORDER_W.merge = v != 0;
    else if (name == "liberty_order_depth") ORDER_W.min_depth = v;
    else if (name == "liberty_w_killer") ORDER_W.killer = value;
    else if (name == "liberty_fix_swap") ORDER_W.fix_swap = v != 0;
    else if (name.rfind("liberty_w_", 0) == 0) {
        const std::string f = name.substr(10);
        double* slot = f == "hs" ? &ORDER_W.hs : f == "block" ? &ORDER_W.block : f == "dn" ? &ORDER_W.dn
            : f == "fh" ? &ORDER_W.fh : f == "th" ? &ORDER_W.th : f == "nb_h" ? &ORDER_W.nb_h
            : f == "bh" ? &ORDER_W.bh : f == "dome" ? &ORDER_W.dome : f == "extra" ? &ORDER_W.extra
            : f == "give_climb" ? &ORDER_W.give_climb : f == "give_win" ? &ORDER_W.give_win
            : f == "dome_block" ? &ORDER_W.dome_block : f == "b_near_ally" ? &ORDER_W.b_near_ally
            : f == "b_near_enemy" ? &ORDER_W.b_near_enemy : f == "up_steps" ? &ORDER_W.up_steps
            : f == "enemy_dist" ? &ORDER_W.enemy_dist
            : f == "wall_climb_h0" ? &ORDER_W.wall_climb_h0
            : f == "wall_climb_h1" ? &ORDER_W.wall_climb_h1
            : f == "wall_threat2" ? &ORDER_W.wall_threat2
            : f == "occ12" ? &ORDER_W.occ12 : f == "vac12" ? &ORDER_W.vac12
            : f == "occ01" ? &ORDER_W.occ01 : f == "vac01" ? &ORDER_W.vac01
            : f == "give_level" ? &ORDER_W.give_level : f == "give_down" ? &ORDER_W.give_down
            : f == "ally_climb" ? &ORDER_W.ally_climb : f == "ally_level" ? &ORDER_W.ally_level
            : f == "my_mob" ? &ORDER_W.my_mob : f == "op_mob" ? &ORDER_W.op_mob : f == "own_t" ? &ORDER_W.own_t : nullptr;
        if (!slot && f.size() == 5 && f.rfind("ht_", 0) == 0 && f[3] >= '0' && f[3] <= '3' && f[4] >= '0' && f[4] <= '3')
            slot = &ORDER_W.ht[f[3] - '0'][f[4] - '0'];
        for (const char* pre : {"dc_", "power_"}) {
            const std::string p = pre;
            if (!slot && f.rfind(p, 0) == 0 && f.size() > p.size()) {
                const int k = std::atoi(f.c_str() + p.size());
                if (k >= 0 && k < 12 && std::to_string(k) == f.substr(p.size()))
                    slot = p == "dc_" ? &ORDER_W.dc[k] : &ORDER_W.power[k];
            }
        }
        if (!slot) return false;
        *slot = value;
    }
    else return false;
    return true;
}

// Probe counters: the ordinal (1 = first searched move, TT move included) of each beta cutoff
// in a full-width node, and how many moves the memory reordered.
struct LibertyStats {
    std::array<std::int64_t, 65> cut_at{};
    std::int64_t cuts = 0;
    std::int64_t cut_ordinal_sum = 0;
    std::int64_t reorders = 0;
    // Premise, at quiet-loop cutoffs after at least one failed sibling: for each feature
    // (ft, to, from, build), how often the cutoff move shares it with a failed sibling, and the
    // expected count if the cutoff move were a random pick among the moves still untried.
    std::int64_t premise_nodes = 0;
    std::array<std::int64_t, 4> premise_cut{};
    std::array<double, 4> premise_chance{};
    // Every move searched after a failed sibling: [feature][shares?] tried count and cutoffs.
    std::array<std::array<std::int64_t, 2>, 4> tried{};
    std::array<std::array<std::int64_t, 2>, 4> tried_cut{};
    void clear() { *this = LibertyStats{}; }
};
inline LibertyStats LIBERTY_STATS;

struct RefutationMemory {
    std::array<std::array<std::uint8_t, 25>, 2> ft{};
    std::array<std::uint8_t, 25> to{};
    std::array<std::uint8_t, 2> from{};
    std::array<std::uint8_t, 25> build{};
    bool active = false;

    static int slot(const Board& board, const Moves::Move& m) {
        return board.get_workers_map()[m.from_sq] & 1;
    }
    void record(const Board& board, const Moves::Move& m) {
        const int s = slot(board, m);
        ++ft[s][m.to_sq];
        ++to[m.to_sq];
        ++from[s];
        ++build[m.build_sq];
        if (m.extra_build_sq.has_value() && *m.extra_build_sq != m.build_sq) ++build[*m.extra_build_sq];
        active = true;
    }
    unsigned shares(const Board& board, const Moves::Move& m) const {
        const int s = slot(board, m);
        bool b = build[m.build_sq] > 0;
        if (m.extra_build_sq.has_value() && *m.extra_build_sq != m.build_sq) b = b || build[*m.extra_build_sq] > 0;
        return (ft[s][m.to_sq] > 0 ? 1u : 0u) | (to[m.to_sq] > 0 ? 2u : 0u) | (from[s] > 0 ? 4u : 0u) | (b ? 8u : 0u);
    }
    int penalty(const Board& board, const Moves::Move& m) const {
        const int s = slot(board, m);
        int b = build[m.build_sq];
        if (m.extra_build_sq.has_value() && *m.extra_build_sq != m.build_sq) b = std::max<int>(b, build[*m.extra_build_sq]);
        return LIBERTY.ft * ft[s][m.to_sq] + LIBERTY.to * to[m.to_sq] + LIBERTY.from * from[s] +
               LIBERTY.build * b;
    }
};

// Pick the best remaining move by score minus the memory's penalty. stable: rotate it into place
// (keeps the rest in their sorted order, as the quiet loop expects); otherwise swap like pick_move.
inline void liberty_pick(std::vector<Moves::Move>& moves, size_t start, const RefutationMemory& mem,
                         const Board& board, bool stable) {
    size_t best = start;
    int best_score = moves[start].score - mem.penalty(board, moves[start]);
    for (size_t i = start + 1; i < moves.size(); ++i) {
        const int s = moves[i].score - mem.penalty(board, moves[i]);
        if (s > best_score) { best = i; best_score = s; }
    }
    if (best == start) return;
    ++LIBERTY_STATS.reorders;
    if (stable) std::rotate(moves.begin() + start, moves.begin() + best, moves.begin() + best + 1);
    else std::swap(moves[start], moves[best]);
}

inline void liberty_premise(const RefutationMemory& mem, const Board& board,
                            const std::vector<Moves::Move>& moves, size_t cut_index) {
    if (!LIBERTY.stats || !mem.active) return;
    std::array<int, 4> hits{};
    for (size_t i = cut_index; i < moves.size(); ++i) {
        const unsigned f = mem.shares(board, moves[i]);
        for (int k = 0; k < 4; ++k) hits[k] += (f >> k) & 1;
    }
    const unsigned fc = mem.shares(board, moves[cut_index]);
    ++LIBERTY_STATS.premise_nodes;
    for (int k = 0; k < 4; ++k) {
        LIBERTY_STATS.premise_cut[k] += (fc >> k) & 1;
        LIBERTY_STATS.premise_chance[k] += double(hits[k]) / double(moves.size() - cut_index);
    }
}

inline void liberty_tried(const RefutationMemory& mem, const Board& board, const Moves::Move& m, bool cut) {
    if (!LIBERTY.stats || !mem.active) return;
    const unsigned f = mem.shares(board, m);
    for (int k = 0; k < 4; ++k) {
        const int sh = (f >> k) & 1;
        ++LIBERTY_STATS.tried[k][sh];
        LIBERTY_STATS.tried_cut[k][sh] += cut;
    }
}

inline void liberty_note(RefutationMemory& mem, const Board& board, const Moves::Move& m, int score, int alpha) {
    if (!LIBERTY.enabled() && !LIBERTY.stats) return;
    if (LIBERTY.independent || score <= alpha - LIBERTY.margin) mem.record(board, m);
}

// Probe hook: called at a quiet-loop cutoff that came after at least one failed sibling, with the
// node's TT move, climbers (all searched) and sorted quiet moves (the cutoff is quiet[cut_index]).
using LibertyHook = void (*)(const Board&, int depth, int beta, const std::optional<Moves::Move>& tt_move,
                             const std::vector<Moves::Move>& climbers, const std::vector<Moves::Move>& quiets,
                             size_t cut_index);
inline LibertyHook LIBERTY_HOOK = nullptr;
// Probe hook at every full-width node after the TT probe, before any move is searched.
using LibertyNodeHook = void (*)(const Board&, int depth, int alpha, int beta, int ply,
                                 const std::optional<Moves::Move>& tt_move, const KillerMoves& killers);
inline LibertyNodeHook LIBERTY_NODE_HOOK = nullptr;

inline void liberty_cut(int ordinal) {
    ++LIBERTY_STATS.cuts;
    LIBERTY_STATS.cut_ordinal_sum += ordinal;
    ++LIBERTY_STATS.cut_at[std::min(ordinal, 64)];
}

inline void pick_move(std::vector<Moves::Move>& moves, size_t start_index) {
    size_t best_idx = start_index;
    int best_score = moves[best_idx].score;
    for (size_t i = start_index + 1; i < moves.size(); ++i) {
        if (moves[i].score > best_score) {
            best_idx = i;
            best_score = moves[i].score;
        }
    }
    if (best_idx != start_index) {
        std::swap(moves[start_index], moves[best_idx]);
    }
}

// Liberty: blend the static eval after each move into its ordering score at deep enough nodes.
inline void liberty_eval_order(std::vector<Moves::Move>& moves, Board& board, int depth) {
    if (ORDER_W.eval_depth <= 0 || depth < ORDER_W.eval_depth) return;
    for (auto& m : moves) {
        if (m.winning || m.score >= 650000) continue;
        board.make_move(m);
        const int e = std::clamp(-evaluate(board), -3000, 3000);
        board.unmake_move(m);
        m.score += static_cast<int>(std::lround(ORDER_W.eval_w * e / 100.0));
    }
}

int search(SearchInfo& search_info, int depth, int ply, int alpha, int beta, TranspositionTable& tt,
    KillerMoves& k_moves, bool allow_null = true);

inline int qsearch(SearchInfo& search_info, int alpha, int beta, KillerMoves& k_moves,
    int ply, int qdepth=0, unsigned visits=0, int credits=1) {
    search_info.nodes++;

    if ((search_info.nodes % CHECK_EVERY) == 0 && (search_info.nodes > search_info.node_limit
            || std::chrono::high_resolution_clock::now() > search_info.end_time)) {
        search_info.quit = true;
        return 0;
    }
    int stand_pat = evaluate(search_info.board);
    if (stand_pat >= beta) {
        return beta;
    }
    if (stand_pat > alpha) {
        alpha = stand_pat;
    }

    auto climber_moves = search_info.board.generate_climber_moves();

    if (climber_moves.empty()) {
        return stand_pat;
    }

    for (const auto& move : climber_moves) {
        if (move.winning) {
            return MATE - ply;
        }
    }

    int searched=0;
    bool visited_to_sq[25] = {false};
    ORDER_W.active = false;
    score_moves(climber_moves, search_info.board, k_moves, ply);

    for (size_t i = 0; i < climber_moves.size(); ++i) {
        pick_move(climber_moves, i);
        auto& move = climber_moves[i];
        if (visited_to_sq[move.to_sq]) {
            continue;
        }
        unsigned next_visits=visits;
        int next_credits=credits;
        ++searched;
        search_info.board.make_move(move);
        visited_to_sq[move.to_sq] = true;
        int score = -qsearch(search_info, -beta, -alpha, k_moves, ply+1,qdepth+1,next_visits,next_credits);
        search_info.board.unmake_move(move);

        if (search_info.quit) return 0;

        if (score >= beta) {
            return beta;
        }
        if (score > alpha) {
            alpha = score;
        }
    }

    return alpha;
}

inline int search(SearchInfo& search_info, int depth, int ply, int alpha, int beta,
    TranspositionTable& tt, KillerMoves& k_moves, bool allow_null) {
    search_info.nodes++;
    if ((search_info.nodes % CHECK_EVERY) == 0 && (search_info.nodes > search_info.node_limit
            || std::chrono::high_resolution_clock::now() > search_info.end_time)) {
        search_info.quit = true;
        search_info.bestMove = nullptr;
        return 0;
    }
    if (depth <= 0) {
        return qsearch(search_info, alpha, beta, k_moves, ply);
    }
    // reverse futility pruning
    auto eval = evaluate(search_info.board);
    if (depth <= RFP_DEPTH && eval >= beta + RFP_MARGIN * depth) {
        return eval;
    }

    if (depth <= RAZOR_DEPTH && eval + RAZOR_MARGIN * depth < alpha) {
        auto qeval = qsearch(search_info, alpha, beta, k_moves, ply);

        if (qeval < alpha) {
            return qeval;
        }
    }

    // Null Move Pruning
    // NULL_R_BY_DEPTH 1: the null-move reduction follows the remaining depth (as its parameter
    // name says) instead of the ply; Solar passes the ply.
#if defined(NULL_R_BY_DEPTH) && NULL_R_BY_DEPTH
    const int null_r = adaptive_null_reduction(depth);
#else
    const int null_r = adaptive_null_reduction(ply);
#endif
    if (allow_null && depth >= null_r + 1 && null_move_allowed(search_info.board, ply)) {
        bool prevent_up = search_info.board.get_prevent_up_next_turn();
        search_info.board.make_null_move();
        int score = -search(search_info, depth - 1 - null_r,
                        ply + 1, -beta, -beta + 1, tt, k_moves, false);
        search_info.board.unmake_null_move(prevent_up);
        if (score >= beta) {
            return beta;
        }
    }
    std::optional<Moves::Move> tt_move_opt;
    std::optional<int> tt_score_opt;
    if (tt.probe(search_info.board, alpha, beta, depth, &tt_move_opt, &tt_score_opt, ply)) {
        return *tt_score_opt;
    }

    int max_score = -MATE * 100;
    std::unique_ptr<Moves::Move> best_move = nullptr;
    int original_alpha = alpha;
    RefutationMemory refuted;
    int searched_ordinal = 0;
    if (LIBERTY_NODE_HOOK) LIBERTY_NODE_HOOK(search_info.board, depth, alpha, beta, ply, tt_move_opt, k_moves);

    if (tt_move_opt.has_value()) {
        const Moves::Move& move = *tt_move_opt;
        if (search_info.board.is_valid_move(move)) {
            if (move.winning) {
                tt.store(search_info.board, move, MATE - ply, depth, 'E', ply);
                search_info.bestMove = std::make_unique<Moves::Move>(move);
                return MATE - ply;
            }

            search_info.board.make_move(move);
            int curr_score = -search(search_info, depth - 1, ply + 1, -beta, -alpha, tt, k_moves);
            search_info.board.unmake_move(move);

            if (search_info.quit) {
                search_info.bestMove = nullptr;
                return 0;
            }
            ++searched_ordinal;
            liberty_note(refuted, search_info.board, move, curr_score, alpha);

            if (curr_score > max_score) {
                max_score = curr_score;
                best_move = std::make_unique<Moves::Move>(move);
                if (max_score > alpha) {
                    if (max_score >= beta) {
                        liberty_cut(searched_ordinal);
                        search_info.bestMove = std::move(best_move);
                        tt.store(search_info.board, *search_info.bestMove, beta, depth, 'B', ply);
                        return beta;
                    }
                    alpha = max_score;
                }
            }
        }
    }
    int move_count = 0;
    auto climber_moves = search_info.board.generate_climber_moves();
    ORDER_W.active = ORDER_W.on && depth >= ORDER_W.min_depth;
    const bool merged = ORDER_W.active && ORDER_W.merge;
    std::vector<Moves::Move> merged_climbers;
    if (merged) {
        for (auto& m : climber_moves) m.climber = true;
        merged_climbers.swap(climber_moves);
    }
    score_moves(climber_moves, search_info.board, k_moves, ply);
    liberty_eval_order(climber_moves, search_info.board, depth);

    for (size_t i = 0; i < climber_moves.size(); ++i) {
        move_count++;
        if (refuted.active && LIBERTY.climbers && LIBERTY.enabled()) liberty_pick(climber_moves, i, refuted, search_info.board, false);
        else pick_move(climber_moves, i);
        auto& move = climber_moves[i];

        if (tt_move_opt.has_value() && move == *tt_move_opt) {
            continue;
        }

        if (move.winning) {
            tt.store(search_info.board, move, MATE - ply, depth, 'E', ply);
            search_info.bestMove = std::make_unique<Moves::Move>(move);
            return MATE - ply;
        }

        int curr_score;
        auto reduction = get_lmr_reduction(depth, move_count);
        search_info.board.make_move(move);
        curr_score = -search(search_info, depth - 1 - reduction, ply + 1, -beta, -alpha, tt, k_moves);

        if (reduction > 0 && curr_score > alpha) {
            curr_score = -search(search_info, depth - 1, ply + 1, -beta, -alpha, tt, k_moves);
        }
        search_info.board.unmake_move(move);

        if (search_info.quit) {
            search_info.bestMove = nullptr;
            return 0;
        }
        ++searched_ordinal;
        liberty_tried(refuted, search_info.board, move, curr_score >= beta);
        liberty_note(refuted, search_info.board, move, curr_score, alpha);

        if (curr_score > max_score) {
            max_score = curr_score;
            best_move = std::make_unique<Moves::Move>(move);
            if (max_score > alpha) {
                if (max_score >= beta) {
                    liberty_cut(searched_ordinal);
                    search_info.bestMove = std::move(best_move);
                    tt.store(search_info.board, *search_info.bestMove, beta, depth, 'B', ply);
                    return beta;
                }
                alpha = max_score;
            }
        }
    }

    auto quiet_moves = search_info.board.generate_quiet_moves();
    if (merged) quiet_moves.insert(quiet_moves.end(), merged_climbers.begin(), merged_climbers.end());

    if (best_move == nullptr && climber_moves.empty() && quiet_moves.empty()) {
        return -MATE + ply;
    }



    ORDER_W.active = ORDER_W.on && depth >= ORDER_W.min_depth;
    score_moves(quiet_moves, search_info.board, k_moves, ply);
    liberty_eval_order(quiet_moves, search_info.board, depth);
    std::sort(quiet_moves.begin(), quiet_moves.end());

    int static_eval = 0;
    const bool can_prune = depth < FUTILITY_PRUNING_MAX_DEPTH && !is_mate(alpha);
    if (can_prune) {
        static_eval = evaluate(search_info.board);
    }

    for (size_t qi = 0; qi < quiet_moves.size(); ++qi) {
        if (refuted.active && LIBERTY.enabled()) liberty_pick(quiet_moves, qi, refuted, search_info.board, true);
        auto& move = quiet_moves[qi];
        if (can_prune) {
            const int margin = FUTILITY_BASE_MARGIN + (FUTILITY_DEPTH_MARGIN * depth * depth);
            if (static_eval + margin <= alpha) {
                if (!merged) break; // Exit the quiet move loop
                if (!move.climber) continue;
            }
        }

        move_count++;
        if (tt_move_opt.has_value() && move == *tt_move_opt) {
            continue;
        }
        if (move.winning) {
            tt.store(search_info.board, move, MATE - ply, depth, 'E', ply);
            k_moves.add(ply, move);
            search_info.bestMove = std::make_unique<Moves::Move>(move);
            return MATE - ply;
        }

        int curr_score;
        auto reduction = get_lmr_reduction(depth, move_count);
        search_info.board.make_move(move);
        curr_score = -search(search_info, depth - 1 - reduction, ply + 1, -beta, -alpha, tt, k_moves);

        if (reduction > 0 && curr_score > alpha) {
            curr_score = -search(search_info, depth - 1, ply + 1, -beta, -alpha, tt, k_moves);
        }
        search_info.board.unmake_move(move);

        if (search_info.quit) {
            search_info.bestMove = nullptr;
            return 0;
        }
        ++searched_ordinal;
        liberty_tried(refuted, search_info.board, move, curr_score >= beta);
        liberty_note(refuted, search_info.board, move, curr_score, alpha);

        if (curr_score > max_score) {
            max_score = curr_score;
            best_move = std::make_unique<Moves::Move>(move);
            if (max_score > alpha) {
                if (max_score >= beta) {
                    liberty_cut(searched_ordinal);
                    liberty_premise(refuted, search_info.board, quiet_moves, qi);
                    if (LIBERTY_HOOK && refuted.active) LIBERTY_HOOK(search_info.board, depth, beta, tt_move_opt, climber_moves, quiet_moves, qi);
                    k_moves.add(ply, move);
                    search_info.bestMove = std::move(best_move);
                    tt.store(search_info.board, *search_info.bestMove, beta, depth, 'B', ply);
                    return beta;
                }
                alpha = max_score;
            }
        }
    }

    search_info.bestMove = std::move(best_move);
    if (!(ply == 0 && search_info.quit) && search_info.bestMove) {
        if (alpha != original_alpha) {
            tt.store(search_info.board, *search_info.bestMove, max_score, depth, 'E', ply);
        } else {
            tt.store(search_info.board, *search_info.bestMove, max_score, depth, 'A', ply);
        }
    }

    return max_score;
}

inline SearchResult get_best_move(
    Board& board,
    int remaining_time_ms,
    TranspositionTable& tt,
    std::optional<int> max_depth = std::nullopt,
    std::optional<std::int64_t> node_budget = std::nullopt)
{
    // Node mode (go maxnodes N): the search is bounded by nodes only, so the same build
    // returns the same move on any machine and under any load. Time limits are disabled.
    auto thinking_time = node_budget ? std::chrono::milliseconds(std::int64_t{1000} * 60 * 60 * 24)
                                     : std::chrono::milliseconds(remaining_time_ms / 10);
    using SearchClock = std::chrono::high_resolution_clock;
    const auto start_time = SearchClock::now();
    const auto end_time = start_time + thinking_time;
    auto previous_depth_end = start_time;

    std::unique_ptr<Moves::Move> best_move = nullptr;
    int prev_score = 0;
    std::int64_t nodes_searched = 0; // To store nodes from last completed iteration
    std::int64_t total_nodes = 0;
    std::int64_t nodes_used = 0;     // all depths so far, including aspiration retries (node mode)
    KillerMoves killers;
    int asp_flips = 0, asp_retries = 0;

    for (int depth = 1; ; ++depth) {
        killers.clear();
        int alpha = std::max(-MATE, prev_score - ASP_WINDOW);
        int beta = std::min(MATE, prev_score + ASP_WINDOW);

        SearchInfo si(board, depth, end_time); // Moved outside the while loop
        if (node_budget) si.node_limit = *node_budget - nodes_used;
        bool failed_low = false, failed_high = false;

        while (true) {
            int score = search(si, depth, 0, alpha, beta, tt, killers);

            if (si.quit) {
                SearchResult result;
                result.best_move = std::move(best_move);
                result.score = prev_score;
                result.nodes = nodes_searched;
                result.total_nodes = total_nodes + si.nodes;
                result.asp_flips = asp_flips;
            result.asp_retries = asp_retries;
            result.completed_depth = depth - 1;
                result.timed_out = true;
                return result;
            }

            if (score <= alpha) {
                failed_low = true;
                if (failed_high) ++asp_flips;
                if (alpha == -MATE) break;
                ++asp_retries;
                alpha = -MATE;
                continue;
            }
            if (score >= beta) {
                failed_high = true;
                if (failed_low) ++asp_flips;
                if (beta == MATE) break;
                ++asp_retries;
                beta = MATE;
                continue;
            }
            prev_score = score;
            break;
        }

        nodes_searched = si.nodes; // Update nodes count after a successful depth search
        total_nodes += si.nodes;
        nodes_used += si.nodes;

        auto [pv_move_ptr, pv_score_opt] = tt.probe_pv_move(board);
        if (pv_move_ptr != nullptr) {
            best_move =  std::make_unique<Moves::Move>(*pv_move_ptr);
            if(pv_score_opt.has_value()) prev_score = *pv_score_opt;
        }

        if (is_mate(prev_score) || (max_depth.has_value() && depth >= *max_depth) || depth >= 100) {
            SearchResult result;
            result.best_move = std::move(best_move);
            result.score = prev_score;
            result.nodes = nodes_searched;
            result.total_nodes = total_nodes;
            result.asp_flips = asp_flips;
            result.asp_retries = asp_retries;
            result.completed_depth = depth;
            return result;
        }

        // Node mode: same next-depth gate as Dusk's clock version, in nodes. Without the
        // gate (DUSK_NEXT_DEPTH_TENTHS == 0) the hard node limit alone ends the search.
        if (node_budget && !max_depth && best_move && DUSK_NEXT_DEPTH_TENTHS > 0
                && 10 * (*node_budget - nodes_used) < DUSK_NEXT_DEPTH_TENTHS * si.nodes) {
            SearchResult result;
            result.best_move = std::move(best_move);
            result.score = prev_score;
            result.nodes = nodes_searched;
            result.total_nodes = total_nodes;
            result.asp_flips = asp_flips;
            result.asp_retries = asp_retries;
            result.completed_depth = depth;
            return result;
        }

        if constexpr (DUSK_NEXT_DEPTH_TENTHS > 0) {
            if (!node_budget && !max_depth && best_move) {
                const auto depth_end = SearchClock::now();
                const auto last_depth_time = depth_end - previous_depth_end;
                if (10 * (end_time - depth_end) < DUSK_NEXT_DEPTH_TENTHS * last_depth_time) {
                    SearchResult result;
                    result.best_move = std::move(best_move);
                    result.score = prev_score;
                    result.nodes = nodes_searched;
                    result.total_nodes = total_nodes;
                    result.asp_flips = asp_flips;
            result.asp_retries = asp_retries;
            result.completed_depth = depth;
                    return result;
                }
                previous_depth_end = depth_end;
            }
        }
    }
}
} // namespace Santorini