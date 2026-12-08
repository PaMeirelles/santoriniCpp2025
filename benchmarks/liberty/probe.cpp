// Liberty probes: fixed-depth search effort and cutoff ordinals under refutation-memory settings.
//   probe search DEPTH [name=value ...] < positions
// prints per position: completed_depth score total_nodes best_move cuts ordinal_sum first_cuts reorders
#include <chrono>
#include <cstdint>
#include <iostream>
#include <string>
#include <random>
#include <sstream>
#include "search.h"

using namespace Santorini;
using Clock = std::chrono::high_resolution_clock;

// label mode: oracle cutter labels for every move at sampled cutoff nodes.
static std::mt19937_64 rng(12345);
static double sample_p = 0.02;
static int min_depth = 2, max_depth = 6;
static TranspositionTable* label_tt = nullptr;
static std::ostream* label_out = nullptr;

static void label_hook(const Board& node, int depth, int beta, const std::optional<Moves::Move>& tt_move,
                       const std::vector<Moves::Move>& climbers, const std::vector<Moves::Move>& quiets,
                       size_t cut_index) {
    if (depth < min_depth || depth > max_depth) return;
    if (std::uniform_real_distribution<double>(0, 1)(rng) >= sample_p) return;
    LIBERTY_HOOK = nullptr;
    LIBERTY.stats = false;
    Board b = node;
    std::ostringstream os;
    os << "{\"d\":" << depth << ",\"cut\":" << cut_index << ",\"pos\":\"" << b.to_text() << "\",\"m\":[";
    bool first = true;
    auto emit = [&](int kind, const Moves::Move& m) {
        int label = 1;
        if (!m.winning) {
            label_tt->clear();
            KillerMoves killers;
            SearchInfo si(b, depth - 1, Clock::now() + std::chrono::hours(1));
            b.make_move(m);
            const int v = -search(si, depth - 1, 1, -beta, -beta + 1, *label_tt, killers);
            b.unmake_move(m);
            label = v >= beta;
        }
        const int extra = m.extra_build_sq.has_value() ? *m.extra_build_sq : -1;
        os << (first ? "" : ",") << '[' << kind << ',' << m.score << ',' << (b.get_workers_map()[m.from_sq] & 1) << ','
           << int(m.from_sq) << ',' << int(m.to_sq) << ',' << int(m.build_sq) << ',' << extra << ',' << label << ',' << int(m.dome) << ']';
        first = false;
    };
    if (tt_move.has_value() && b.is_valid_move(*tt_move)) emit(0, *tt_move);
    for (const auto& m : climbers) if (!(tt_move.has_value() && m == *tt_move)) emit(1, m);
    for (const auto& m : quiets) if (!(tt_move.has_value() && m == *tt_move)) emit(2, m);
    os << "]}";
    (*label_out) << os.str() << '\n';
    LIBERTY.stats = true;
    LIBERTY_HOOK = label_hook;
}

// nodes mode: every node type, two labels per move (cut at beta, 1-ply value).
static int root_id = 0;
static void node_hook(const Board& node, int depth, int alpha, int beta, int ply,
                      const std::optional<Moves::Move>& tt_move, const KillerMoves& killers) {
    if (depth < min_depth || depth > max_depth) return;
    double p = sample_p;
    for (int d = 2; d < depth; ++d) p *= 3;
    if (std::uniform_real_distribution<double>(0, 1)(rng) >= p) return;
    LIBERTY_NODE_HOOK = nullptr;
    Board b = node;
    auto climbers = b.generate_climber_moves();
    auto quiets = b.generate_quiet_moves();
    score_moves(climbers, b, killers, ply);
    score_moves(quiets, b, killers, ply);
    for (size_t i = 0; i < climbers.size(); ++i) pick_move(climbers, i);
    std::sort(quiets.begin(), quiets.end());
    std::ostringstream os;
    os << "{\"root\":" << root_id << ",\"d\":" << depth << ",\"a\":" << alpha << ",\"b\":" << beta
       << ",\"ply\":" << ply << ",\"pos\":\"" << b.to_text() << "\",\"m\":[";
    bool first = true;
    auto emit = [&](int kind, const Moves::Move& m) {
        int cut = 1, val = MATE;
        if (!m.winning) {
            KillerMoves k1, k2;
            label_tt->clear();
            SearchInfo si(b, depth - 1, Clock::now() + std::chrono::hours(1));
            b.make_move(m);
            cut = -search(si, depth - 1, ply + 1, -beta, -beta + 1, *label_tt, k1) >= beta;
            label_tt->clear();
            SearchInfo s2(b, 1, Clock::now() + std::chrono::hours(1));
            val = -search(s2, 1, ply + 1, -MATE * 10, MATE * 10, *label_tt, k2);
            b.unmake_move(m);
        }
        const int extra = m.extra_build_sq.has_value() ? *m.extra_build_sq : -1;
        os << (first ? "" : ",") << '[' << kind << ',' << m.score << ',' << int(m.from_sq) << ',' << int(m.to_sq)
           << ',' << int(m.build_sq) << ',' << extra << ',' << int(m.dome) << ',' << int(m.from2) << ','
           << int(m.to2) << ',' << int(m.winning) << ',' << cut << ',' << val << ']';
        first = false;
    };
    if (tt_move.has_value() && b.is_valid_move(*tt_move)) emit(0, *tt_move);
    for (const auto& m : climbers) if (!(tt_move.has_value() && m == *tt_move)) emit(1, m);
    for (const auto& m : quiets) if (!(tt_move.has_value() && m == *tt_move)) emit(2, m);
    os << "]}";
    (*label_out) << os.str() << std::endl;
    LIBERTY_NODE_HOOK = node_hook;
}

int main(int argc, char** argv) {
    if (argc < 3) return 1;
    const std::string mode = argv[1];
    const int depth = std::stoi(argv[2]);
    for (int i = 3; i < argc; ++i) {
        const std::string kv = argv[i];
        const auto eq = kv.find('=');
        if (eq == std::string::npos) return 2;
        const std::string name = kv.substr(0, eq);
        const double value = std::stod(kv.substr(eq + 1));
        if (!set_search_param(name, value) && !set_eval_param(name, value)) {
            std::cerr << "unknown " << name << '\n';
            return 2;
        }
    }
    if (mode == "scores") {
        // per move: Fiesta score, then the fitted score (ORDER_W active, no killers)
        std::string pos;
        KillerMoves none;
        while (std::cin >> pos) {
            Board b(pos);
            auto ms = b.generate_climber_moves();
            auto qs = b.generate_quiet_moves();
            ms.insert(ms.end(), qs.begin(), qs.end());
            ORDER_W.active = false;
            score_moves(ms, b, none, 0);
            auto fitted = ms;
            ORDER_W.active = true;
            score_moves(fitted, b, none, 0);
            for (size_t i = 0; i < ms.size(); ++i) {
                const auto& m = ms[i];
                std::cout << pos << ' ' << m.score << ' ' << int(m.from_sq) << ' ' << int(m.to_sq) << ' ' << int(m.build_sq) << ' '
                          << (m.extra_build_sq ? int(*m.extra_build_sq) : -1) << ' ' << int(m.dome) << ' ' << int(m.from2) << ' '
                          << int(m.to2) << ' ' << int(m.winning) << ' ' << fitted[i].score << std::endl;
            }
        }
        return 0;
    }
    if (mode != "search" && mode != "budget" && mode != "premise" && mode != "label" && mode != "nodes") return 1;
    if (mode == "nodes") {
        LIBERTY_NODE_HOOK = node_hook;
        label_tt = new TranspositionTable(1 << 16);
        label_out = &std::cerr;
        if (const char* e = std::getenv("LIBERTY_P")) sample_p = std::stod(e);
        if (const char* e = std::getenv("LIBERTY_SEED")) rng.seed(std::stoull(e));
        if (const char* e = std::getenv("LIBERTY_ROOT0")) root_id = std::stoi(e) - 1;
    }
    if (mode == "label") {
        LIBERTY.stats = true;
        LIBERTY_HOOK = label_hook;
        label_tt = new TranspositionTable(1 << 16);
        label_out = &std::cerr;
        if (const char* e = std::getenv("LIBERTY_P")) sample_p = std::stod(e);
        if (const char* e = std::getenv("LIBERTY_SEED")) rng.seed(std::stoull(e));
    }
    if (mode == "premise") LIBERTY.stats = true;
    TranspositionTable table;
    std::string position;
    std::int64_t budget = 0;
    while (mode == "budget" ? bool(std::cin >> budget >> position) : bool(std::cin >> position)) {
        Board board(position);
        ++root_id;
        table.clear();
        LIBERTY_STATS.clear();
        const auto start = Clock::now();
        auto result = mode == "budget"
            ? get_best_move(board, 3600000, table, std::nullopt, budget)
            : get_best_move(board, 3600000, table, depth);
        const auto us = std::chrono::duration_cast<std::chrono::microseconds>(Clock::now() - start).count();
        std::cout << result.completed_depth << ' ' << result.score << ' ' << result.total_nodes << ' '
                  << (result.best_move ? result.best_move->to_text(board) : "none") << ' '
                  << LIBERTY_STATS.cuts << ' ' << LIBERTY_STATS.cut_ordinal_sum << ' '
                  << LIBERTY_STATS.cut_at[1] << ' ' << LIBERTY_STATS.reorders << ' ' << us;
        if (mode == "premise") {
            const auto& t = LIBERTY_STATS;
            std::cout << ' ' << t.premise_nodes;
            for (int k = 0; k < 4; ++k) std::cout << ' ' << t.premise_cut[k] << ' ' << t.premise_chance[k];
            for (int k = 0; k < 4; ++k)
                std::cout << ' ' << t.tried[k][0] << ' ' << t.tried_cut[k][0] << ' ' << t.tried[k][1] << ' ' << t.tried_cut[k][1];
        }
        std::cout << std::endl;
    }
    return 0;
}
