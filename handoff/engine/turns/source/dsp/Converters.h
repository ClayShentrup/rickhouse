// The way up to the engine's inner rate and back down. SPDX-License-Identifier: AGPL-3.0-or-later
// Rootstock's polyphase half-bands, one per factor of two; under 22.05 kHz host rate the outermost one is a linear-phase FIR half-band instead. The recursive
// half-bands are flat in level but not in delay: it climbs toward the band edge, which at 44.1 kHz lies above everything a guitar has and at 8 to 16 kHz lies over
// its own harmonics. Delaying those against the rest reshapes every wave the amp then clips (up to 2.7 dB in a third octave against 48 kHz at 8 and 11 kHz; at 22.05 kHz under 0.1). The FIR (Hanwell's
// and Rindu's): a Kaiser-windowed sinc, passband to 0.4535 fs, stopband from 0.5465 fs at 100 dB or more, 153 taps, half of them zero.
#pragma once
#include "../../extern/rootstock/include/rootstock/dsp/oversampling.h"
#include <algorithm>
#include <cmath>
#include <complex>

namespace rickhouse {
namespace rs = rootstock::dsp;
struct FirHalfband {
    static constexpr int kMaxM = 48;   // 100 dB takes M = 38
    double h[2 * kMaxM] = {}, xu[4 * kMaxM] = {}, v0[4 * kMaxM] = {}, v1[kMaxM + 1] = {}; int M = 0, iu = 0, id = 0, jd = 0;
    // the odd taps (k = 0 .. 2M-1) for M, DC exact (each output phase of the interpolator at unit gain), reversed for a forward
    // dot product over the history; the center tap is 1/2 and every other even tap 0
    void taps(int m, double beta) {
        M = m; const int c = 2 * M; double sum = 0, t1[2 * kMaxM];
        auto bessel0 = [](double x) { double s = 1, t = 1; for (int k = 1; k < 80; ++k) { t *= (x / (2 * k)) * (x / (2 * k)); s += t; } return s; };
        for (int k = 0; k < 2 * M; ++k) {
            const int i = 2 * k + 1; const double t = 0.5 * (i - c), r = (double)(i - c) / c;
            t1[k] = 0.5 * std::sin(3.14159265358979323846 * t) / (3.14159265358979323846 * t) * bessel0(beta * std::sqrt(std::max(0.0, 1 - r * r))) / bessel0(beta); sum += t1[k];
        }
        for (int k = 0; k < 2 * M; ++k) h[2 * M - 1 - k] = t1[k] * 0.5 / sum;
    }
    // the interpolator's response at w radians per 2x-rate sample
    std::complex<double> response(double w) const {
        std::complex<double> z = std::polar(0.5, -w * 2 * M);
        for (int k = 0; k < 2 * M; ++k) z += h[2 * M - 1 - k] * std::polar(1.0, -w * (2 * k + 1));   // (a tap can be negative: polar needs rho >= 0)
        return z;
    }
    // its worst level from 0.5465 fs to fs (fs: the host rate), in dB
    double stopbandDb() const {
        double worst = -400;
        for (int i = 0; i <= 1000; ++i) worst = std::max(worst, 20 * std::log10(std::max(1e-30, std::abs(response(3.14159265358979323846 * (0.5465 + (1 - 0.5465) * i / 1000.0))))));
        return worst;
    }
    void design(double attenDb) {
        const double df = (0.5465 - 0.4535) / 2, beta = 0.1102 * (attenDb - 8.7);
        int m = ((int)std::ceil((attenDb - 8) / (2.285 * 2 * 3.14159265358979323846 * df)) + 3) / 4;
        for (taps(m, beta); stopbandDb() > -attenDb && m < kMaxM; taps(++m, beta)) {}
        reset();
    }
    void reset() { std::fill(std::begin(xu), std::end(xu), 0.0); std::fill(std::begin(v0), std::end(v0), 0.0); std::fill(std::begin(v1), std::end(v1), 0.0); iu = id = jd = 0; }
    int delay() const { return M; }   // host samples, each way
    // x[n] in, the 2x stream's w[2n] = x[n - M] and w[2n+1] = sum 2 h[2k+1] x[n-k] out
    inline void up(double x, double& a, double& b) {
        const int N = 2 * M; xu[iu] = xu[iu + N] = x;
        const double* q = &xu[iu + 1];   // x[n-N+1] .. x[n], oldest first
        double s = 0; for (int k = 0; k < N; ++k) s += h[k] * q[k];
        a = q[N - 1 - M]; b = 2 * s; iu = iu + 1 == N ? 0 : iu + 1;
    }
    // the 2x stream's pair (v[2n], v[2n+1]) in, y[n] = sum h[m] v[2n - m] out: the center tap's v[2n - 2M] is the even stream M
    // back, and the odd taps' v[2n - 2k - 1] the odd stream's v[2(n-1-k) + 1], k = 0 .. 2M-1
    inline double down(double e, double o) {
        const int N = 2 * M; const double* q = &v0[id];   // the odd stream's last N, oldest first (before this one)
        double s = 0; for (int k = 0; k < N; ++k) s += h[k] * q[k];
        v0[id] = v0[id + N] = o; id = id + 1 == N ? 0 : id + 1;
        v1[jd] = e; jd = jd + 1 == M + 1 ? 0 : jd + 1; const double ed = v1[jd];   // the even stream M back
        return s + 0.5 * ed;
    }
};
class Converters {
public:
    static bool linear(double hostRate) { return hostRate < 22050; }
    void prepare(double hostRate, int factor) {
        on_ = linear(hostRate) && factor >= 2; os_ = factor; if (on_) { fu_.design(rs::halfband::standard.targetDb); fd_ = fu_; factor /= 2; }
        o_.prepare(factor); reset();
        // the delay both ways, at low frequencies: the impulse response's first moment. A host shifts its other tracks by this much
        double u[rs::kMaxOversampling], a = 0, b = 0; for (int n = 0; n < 4096; ++n) { up(n == 0 ? 1.0 : 0.0, u); const double h = down(u); a += n * h; b += h; } delay_ = a / b; reset();
    }
    void reset() { o_.reset(); if (on_) { fu_.reset(); fd_.reset(); } }
    inline void up(double x, double* out) noexcept {
        if (!on_) { o_.up(x, out); return; }
        double a, b; fu_.up(x, a, b); o_.up(a, out); o_.up(b, out + os_ / 2);
    }
    inline double down(const double* in) noexcept {
        if (!on_) return o_.down(in);
        const double a = o_.down(in), b = o_.down(in + os_ / 2); return fd_.down(a, b);
    }
    double delay() const { return delay_; }                      // host samples: 5.8 at 44.1 and 48 kHz, 2 x 38 more under 22.05 kHz
    int latency() const { return (int)std::lround(delay_); }
private:
    rs::Oversampler o_; FirHalfband fu_, fd_; bool on_ = false; int os_ = 1; double delay_ = 0;
};
}  // namespace rickhouse
