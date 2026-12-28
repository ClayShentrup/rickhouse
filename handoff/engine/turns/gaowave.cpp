// gaowave GAIN TREBLE BASS out.txt: what the amp gives Clip's follower on the hard chord (clip_turn.py hard(): the jack, .958 V peak), one settled period of 1/55 s, 873 points, volts, mean taken off (as clip_chord.txt)
#include <cstdio>
#include <cstdlib>
#include <vector>
#include <cmath>
#include <algorithm>
#include <memory>
#define private public
#include "source/dsp/Rickhouse.h"
#undef private
using namespace rickhouse;
int main(int n, char** a) {
    if (n != 5) return 2; constexpr int NW = 873, UP = 8, NP = NW * UP; const double P = 1.0 / 55, T = P / NP, pi = 3.14159265358979323846; auto c = std::make_unique<Circuit>();
    c->k[Circuit::Gain] = std::atof(a[1]); c->k[Circuit::Treble] = std::atof(a[2]); c->k[Circuit::Bass] = std::atof(a[3]); c->k[Circuit::Shade] = 5; c->k[Circuit::Clip] = c->k[Circuit::Sag] = c->k[Circuit::Reverb] = 0; c->k[Circuit::Master] = 10; c->prepare(T, T * UP);
    std::vector<double> x(NP), y(NP), z(NP); double pk = 0; for (int i = 0; i < NP; ++i) { const double t = i * T; x[i] = std::sin(2 * pi * 110 * t) + .7 * std::sin(2 * pi * 165 * t + 1) + .5 * std::sin(2 * pi * 220 * t + 2) + .35 * std::sin(2 * pi * 275 * t + .5); pk = std::max(pk, std::abs(x[i])); }
    const int K = 330; for (int k = 0; k < K; ++k) for (int i = 0; i < NP; ++i) { c->tick(x[i] * .958 / pk * std::min((k * P + i * T) / .02, 1.0), 0); c->iPos_ = c->iNeg_ = 0; c->vp_ = 26.4; c->vn_ = -26.4; if (k == K - 2) z[i] = c->t.gao; if (k == K - 1) y[i] = c->t.gao; }
    double m = 0, d = 0, r = 0, lo = 1e9, hi = -1e9; for (double v : y) m += v / NP; for (int i = 0; i < NP; ++i) { d = std::max(d, std::abs(y[i] - z[i])); y[i] -= m; r += y[i] * y[i] / NP; lo = std::min(lo, y[i]); hi = std::max(hi, y[i]); }
    FILE* f = std::fopen(a[4], "w"); for (int k = 0; k < NW; ++k) std::fprintf(f, "%.6f\n", y[k * UP]); std::fclose(f); std::printf("Gain %s Treble %s Bass %s: %.3f to %.3f V, %.4f V rms, mean %.4f, last two periods within %.5f V, unsolved %d\n", a[1], a[2], a[3], lo, hi, std::sqrt(r), m, d, c->unsolved()); return 0; }
