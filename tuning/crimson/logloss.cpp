// Crimson cheap probe: static eval log loss on game positions over a grid of
// (semi_trap_factor_up, semi_trap_factor_level). Input lines "<position> <gray_won> <game>".
// Score is from Gray's view; p = sigmoid(score / s) with s refitted on all positions at
// factors (1, 1) and kept for every grid point. "up" positions have a worker semi-trapped by
// enemies standing one level up only (or Hephaestus level, below h2); "level" positions have
// one walled by an enemy level or below. Differences vs (1, 1) carry a game-clustered SE.
// Usage: logloss POSITIONS.txt value...   (grid = values x values, 1 always included)
#include <algorithm>
#include <cmath>
#include <cstdio>
#include <fstream>
#include <map>
#include <vector>
#include "evaluation.h"
using namespace Santorini;

static double pos_loss(int score, int y, double s) {
    double p = 1.0 / (1.0 + std::exp(-score / s));
    p = std::min(std::max(p, 1e-6), 1 - 1e-6);
    return y ? -std::log(p) : -std::log(1 - p);
}
static double loss(const std::vector<int>& sc, const std::vector<int>& y, double s) {
    double t = 0;
    for (size_t i = 0; i < sc.size(); ++i) t += pos_loss(sc[i], y[i], s);
    return t / sc.size();
}
static std::vector<int> eval_all(const std::vector<Board>& bs, double up, double level) {
    SEMI_TRAP_FACTOR_UP = up; SEMI_TRAP_FACTOR_LEVEL = level;
    std::vector<int> sc; sc.reserve(bs.size());
    for (auto& b : bs) sc.push_back(score_position(b));
    return sc;
}

int main(int argc, char** argv) {
    std::ifstream in(argv[1]);
    std::vector<Board> boards; std::vector<int> y, game;
    std::string line;
    while (std::getline(in, line)) {
        auto s2 = line.rfind(' '), s1 = line.rfind(' ', s2 - 1);
        if (s2 == std::string::npos || s1 == std::string::npos) continue;
        boards.emplace_back(line.substr(0, s1));
        y.push_back(std::stoi(line.substr(s1 + 1, s2 - s1 - 1)));
        game.push_back(std::stoi(line.substr(s2 + 1)));
    }
    std::vector<double> vals = {1.0};
    for (int i = 2; i < argc; ++i) vals.push_back(std::atof(argv[i]));
    const auto base = eval_all(boards, 1, 1);
    double lo = 100, hi = 3000;
    for (int it = 0; it < 80; ++it) {
        double a = lo + (hi - lo) / 3, b = hi - (hi - lo) / 3;
        if (loss(base, y, a) < loss(base, y, b)) hi = b; else lo = a;
    }
    const double scale = (lo + hi) / 2;
    const auto up0 = eval_all(boards, 0, 1), lev0 = eval_all(boards, 1, 0);
    std::vector<char> is_up(boards.size()), is_lev(boards.size());
    long n_up = 0, n_lev = 0, n_both = 0;
    for (size_t i = 0; i < boards.size(); ++i) {
        is_up[i] = up0[i] != base[i]; is_lev[i] = lev0[i] != base[i];
        n_up += is_up[i]; n_lev += is_lev[i]; n_both += is_up[i] && is_lev[i];
    }
    std::printf("positions %zu (games %d), scale %.0f, base loss %.5f\n", boards.size(), game.back() + 1,
                scale, loss(base, y, scale));
    std::printf("live: up %ld (%.2f%%), level %ld (%.2f%%), both %ld\n", n_up, 100.0 * n_up / boards.size(),
                n_lev, 100.0 * n_lev / boards.size(), n_both);
    std::printf("loss change x1000 vs (1,1) per position of the subset, +- game-clustered SE\n");
    for (double fu : vals) for (double fl : vals) {
        if (fu == 1.0 && fl == 1.0) continue;
        const auto sc = eval_all(boards, fu, fl);
        std::map<int, double> d_up, d_lev, d_all;
        double s_up = 0, s_lev = 0, s_all = 0;
        for (size_t i = 0; i < boards.size(); ++i) {
            const double d = pos_loss(sc[i], y[i], scale) - pos_loss(base[i], y[i], scale);
            if (d == 0) continue;
            d_all[game[i]] += d; s_all += d;
            if (is_up[i]) { d_up[game[i]] += d; s_up += d; }
            if (is_lev[i]) { d_lev[game[i]] += d; s_lev += d; }
        }
        // SE of a sum over independent games, scaled to a per-position mean.
        const auto se = [](const std::map<int, double>& m, long n) {
            double v = 0; for (auto& [g, x] : m) v += x * x; return std::sqrt(v) / std::max(1L, n) * 1000;
        };
        std::printf("up %.2f level %.2f: up-live %+7.2f +- %.2f   level-live %+7.2f +- %.2f   all %+7.4f +- %.4f\n",
                    fu, fl, 1000 * s_up / std::max(1L, n_up), se(d_up, n_up),
                    1000 * s_lev / std::max(1L, n_lev), se(d_lev, n_lev),
                    1000 * s_all / boards.size(), se(d_all, (long)boards.size()));
    }
}
