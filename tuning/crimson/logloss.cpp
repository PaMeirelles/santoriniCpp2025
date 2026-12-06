// Crimson cheap probe: static eval log loss on game positions for several semi_trap_factor
// values. Input lines "<position> <gray_won>". Score is from Gray's view; p = sigmoid(score/s)
// with the Dusk scale 521.7 and with a per-factor refitted scale.
// Usage: logloss POSITIONS.txt factor...
#include <cmath>
#include <cstdio>
#include <fstream>
#include <sstream>
#include <vector>
#include "evaluation.h"
using namespace Santorini;

static double loss(const std::vector<int>& sc, const std::vector<int>& y, const std::vector<char>& use, double s) {
    double tot = 0; long n = 0;
    for (size_t i = 0; i < sc.size(); ++i) {
        if (!use[i]) continue;
        double p = 1.0 / (1.0 + std::exp(-sc[i] / s));
        p = std::min(std::max(p, 1e-6), 1 - 1e-6);
        tot += y[i] ? -std::log(p) : -std::log(1 - p); ++n;
    }
    return tot / std::max(1L, n);
}
static double best_scale(const std::vector<int>& sc, const std::vector<int>& y, const std::vector<char>& use) {
    double lo = 100, hi = 3000;
    for (int it = 0; it < 80; ++it) {
        double a = lo + (hi - lo) / 3, b = hi - (hi - lo) / 3;
        if (loss(sc, y, use, a) < loss(sc, y, use, b)) hi = b; else lo = a;
    }
    return (lo + hi) / 2;
}

int main(int argc, char** argv) {
    std::ifstream in(argv[1]);
    std::vector<Board> boards; std::vector<int> y;
    std::string line;
    while (std::getline(in, line)) {
        auto sp = line.rfind(' ');
        if (sp == std::string::npos) continue;
        boards.emplace_back(line.substr(0, sp));
        y.push_back(std::stoi(line.substr(sp + 1)));
    }
    std::vector<double> factors = {1.0};
    for (int i = 2; i < argc; ++i) factors.push_back(std::atof(argv[i]));
    std::vector<std::vector<int>> scores;
    for (double f : factors) {
        SEMI_TRAP_FACTOR = f;
        std::vector<int> sc; sc.reserve(boards.size());
        for (auto& b : boards) sc.push_back(score_position(b));
        scores.push_back(std::move(sc));
    }
    // Live = some factor changes the score (a semi-trapped worker exists, with nonzero score).
    SEMI_TRAP_FACTOR = 0.0;
    std::vector<char> all(boards.size(), 1), live(boards.size(), 0);
    long n_live = 0;
    for (size_t i = 0; i < boards.size(); ++i)
        if (score_position(boards[i]) != scores[0][i]) { live[i] = 1; ++n_live; }
    std::printf("positions %zu, live %ld (%.2f%%)\n", boards.size(), n_live, 100.0 * n_live / boards.size());
    for (size_t k = 0; k < factors.size(); ++k) {
        double s_all = best_scale(scores[k], y, all);
        std::printf("factor %.2f: all %.5f (refit %.5f @%.0f)  live %.5f (refit-all-scale %.5f)\n",
                    factors[k], loss(scores[k], y, all, 521.7), loss(scores[k], y, all, s_all), s_all,
                    loss(scores[k], y, live, 521.7), loss(scores[k], y, live, s_all));
    }
}
