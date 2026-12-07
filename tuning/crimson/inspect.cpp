// Crimson: per wall type (up / level), how often the walled side actually wins vs what the eval
// predicts at factor 1 and 0.25, split by the enemy god; prints example positions.
// Usage: inspect POSITIONS.txt SCALE [examples per type]
#include <cmath>
#include <cstdio>
#include <fstream>
#include <map>
#include <string>
#include <vector>
#include "evaluation.h"
using namespace Santorini;

static int ev(const Board& b, double up, double lev) {
    SEMI_TRAP_FACTOR_UP = up; SEMI_TRAP_FACTOR_LEVEL = lev; return score_position(b);
}
struct Acc { long n = 0; double win = 0, p1 = 0, p25 = 0; };

int main(int argc, char** argv) {
    std::ifstream in(argv[1]);
    const double scale = std::atof(argv[2]);
    const int examples = argc > 3 ? std::atoi(argv[3]) : 4;
    const char* gods = "0123456789AH";
    std::map<std::string, Acc> acc;
    std::map<std::string, int> shown;
    std::string line;
    const auto sig = [&](int s) { return 1.0 / (1.0 + std::exp(-s / scale)); };
    while (std::getline(in, line)) {
        auto s2 = line.rfind(' '), s1 = line.rfind(' ', s2 - 1);
        const std::string pos = line.substr(0, s1);
        const int gray_won = std::stoi(line.substr(s1 + 1, s2 - s1 - 1));
        Board b(pos);
        const int base = ev(b, 1, 1);
        for (int type = 0; type < 2; ++type) {
            const int d = type == 0 ? ev(b, 0, 1) - base : ev(b, 1, 0) - base;
            if (d == 0) continue;
            const bool gray_walled = d < 0;   // zeroing a walled gray worker lowers Gray's score
            const int s25 = type == 0 ? ev(b, 0.25, 1) : ev(b, 1, 0.25);
            const double sign = gray_walled ? 1 : -1;
            const char enemy = pos[gray_walled ? 52 : 51];
            for (std::string key : {std::string(type == 0 ? "up" : "level"),
                                    std::string(type == 0 ? "up" : "level") + " vs god " + enemy}) {
                auto& a = acc[key];
                a.n++; a.win += gray_walled ? gray_won : 1 - gray_won;
                a.p1 += sig(sign * base); a.p25 += sig(sign * s25);
            }
            std::string key = type == 0 ? "up" : "level";
            if (shown[key] < examples && pos[gray_walled ? 52 : 51] != '3') {
                shown[key]++;
                std::printf("--- %s wall, walled side %s (gods %c%c), walled side %s, eval p(walled wins) %.2f -> %.2f at 0.25\n",
                            key.c_str(), gray_walled ? "Gray" : "Blue", pos[51], pos[52],
                            (gray_walled ? gray_won : 1 - gray_won) ? "WON" : "lost", sig(sign * base), sig(sign * s25));
                std::printf("    %s\n", pos.c_str());
                for (int r = 0; r < 5; ++r) {
                    std::printf("    ");
                    for (int c = 0; c < 5; ++c) {
                        const int sq = 5 * r + c;
                        const char h = pos[2 * sq], o = pos[2 * sq + 1];
                        std::printf(" %c%c", h == '4' ? 'X' : h, o == 'N' ? '.' : o);
                    }
                    std::printf("\n");
                }
            }
        }
    }
    (void)gods;
    std::printf("\ntype: n, walled side's actual win rate, eval prediction at factor 1 -> 0.25\n");
    for (auto& [k, a] : acc)
        if (a.n >= 20)
            std::printf("%-16s n %5ld  actual %.3f  pred %.3f -> %.3f\n", k.c_str(), a.n, a.win / a.n, a.p1 / a.n, a.p25 / a.n);
}
