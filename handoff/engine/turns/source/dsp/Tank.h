// The spring tank of tools/spring.py as running filters. SPDX-License-Identifier: AGPL-3.0-or-later
// Coil current in, the output transducer's volts out, at the tank's own rate (44.1, 48 or 64 kHz: kTank). Three springs; each is a loop of 100 stretched all-passes
// (the chirps, up to 4 kHz at every rate) and a loop of 200 plain all-passes 30 dB below it. It runs in blocks of kBlock samples: every loop is longer than that.
#pragma once
#include <cmath>
#include <cstring>
#include "RickhouseValues.h"

namespace rickhouse {
class Tank {
public:
    void prepare(double rate) {
        int b = 0; for (int i = 1; i < 3; ++i) if (std::abs(std::log(values::kTank[i].rate / rate)) < std::abs(std::log(values::kTank[b].rate / rate))) b = i;
        d_ = values::kTank[b]; reset();
    }
    void reset() { std::memset(low_, 0, sizeof low_); std::memset(part_, 0, sizeof part_); std::memset(high_, 0, sizeof high_); std::memset(loopL_, 0, sizeof loopL_); std::memset(loopH_, 0, sizeof loopH_); std::memset(z_, 0, sizeof z_); pos_ = 0; tick_ = 0; }
    inline double process(double x) noexcept {
        double lo = 0, hi = 0; x += 1e-24;   // (over the denormals)
        const int p = pos_, st = d_.stretch, t = tick_;
        alignas(16) double a[4], b[4];
        for (int s = 0; s < 3; ++s) { a[s] = x + d_.gain[s] * loopL_[s][(p - d_.low[s]) & kMask]; b[s] = x + values::kTankWideLoop * loopH_[s][(p - d_.high[s]) & kMask]; }
        a[3] = b[3] = 0;
        // (a + z^-K) / (1 + a z^-K), one section after another: y = a (x - y_K) + x_K; section m's delayed output is section m + 1's delayed input
        // (z^-K is the ring's oldest place; where K isn't a whole number the ring is one longer and a first-order all-pass makes up the rest)
        double(*w)[4] = low_[t];
        if (d_.frac != 0) {
            const double(*n)[4] = low_[t == st ? 0 : t + 1];
            for (int m = 0; m <= values::kTankLow; ++m) for (int s = 0; s < 4; ++s) part_[m][s] = d_.frac * (n[m][s] - part_[m][s]) + w[m][s];
            for (int m = 0; m < values::kTankLow; ++m) for (int s = 0; s < 4; ++s) { const double y = values::kTankA1 * (a[s] - part_[m + 1][s]) + part_[m][s]; w[m][s] = a[s]; a[s] = y; }
        } else for (int m = 0; m < values::kTankLow; ++m) for (int s = 0; s < 4; ++s) { const double y = values::kTankA1 * (a[s] - w[m + 1][s]) + w[m][s]; w[m][s] = a[s]; a[s] = y; }
        for (int s = 0; s < 4; ++s) w[values::kTankLow][s] = a[s];
        for (int m = 0; m < values::kTankHigh; ++m) for (int s = 0; s < 4; ++s) { const double y = values::kTankA2 * (b[s] - high_[m + 1][s]) + high_[m][s]; high_[m][s] = b[s]; b[s] = y; }
        for (int s = 0; s < 4; ++s) high_[values::kTankHigh][s] = b[s];
        for (int s = 0; s < 3; ++s) { loopL_[s][p] = a[s]; loopH_[s][p] = b[s]; lo += a[s]; hi += d_.wide[s] * b[s]; }
        for (int i = 0; i < 5; ++i) lo = biquad(d_.lp[i], z_[i], lo);
        pos_ = (p + 1) & kMask; tick_ = t + 1 == st + (d_.frac != 0) ? 0 : t + 1;
        return d_.level * biquad(d_.hp, z_[5], lo + hi);
    }
private:
    static constexpr int kLen = 4096, kMask = kLen - 1, kMaxStretch = 8;
    static inline double biquad(const double* c, double* z, double x) noexcept { const double y = c[0] * x + z[0]; z[0] = c[1] * x - c[3] * y + z[1]; z[1] = c[2] * x - c[4] * y; return y; }
    values::TankDesign d_{};
    alignas(16) double low_[kMaxStretch][values::kTankLow + 1][4], part_[values::kTankLow + 1][4], high_[values::kTankHigh + 1][4], loopL_[3][kLen], loopH_[3][kLen], z_[6][2]; int pos_ = 0, tick_ = 0;
};
}  // namespace rickhouse
