// CircuitKit: small circuits solved sample by sample. SPDX-License-Identifier: AGPL-3.0-or-later
//   Net          a linear network of R, C, L and op-amps by the trapezoidal rule, reduced to a few small matrices
//   Curve        a one-dimensional curve in a cubic Hermite table
//   JfetStage    one J201 on resistances to the gate's, source's and drain's open-circuit voltages
//   JfetPair     two J201 with their sources joined
// Nothing here allocates. Signals are volts and amperes.
#pragma once
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstring>
#include "../../extern/rootstock/include/rootstock/dsp/jfet.h"
#include "RickhouseValues.h"

namespace rickhouse::kit {
constexpr double kPi = 3.14159265358979323846;
constexpr double kVt = 1.380649e-23 * 300.15 / 1.602176634e-19;   // kT/q at ngspice's 27 C
constexpr int kGround = -1;

// exp in plain arithmetic (reduction by ln 2, then a polynomial): the same bits on every machine and in the browser, and no library call.
// |r| <= ln2/2, degree 9: relative error under 1e-12
inline double fastExp(double x) noexcept {
    x = x < 700 ? (x > -700 ? x : -700) : 700;
    const double k = std::floor(x * 1.4426950408889634 + 0.5), r = (x - k * 0.693147180369123816490) - k * 1.90821492927058770002e-10, r2 = r * r;
    const double a = 1 + r, b = 0.5 + r * (1.0 / 6), c = 1.0 / 24 + r * (1.0 / 120), d = 1.0 / 720 + r * (1.0 / 5040), e = 1.0 / 40320 + r * (1.0 / 362880), r4 = r2 * r2;
    const double p = (a + r2 * b) + r4 * ((c + r2 * d) + r4 * e);
    const std::uint64_t bits = (std::uint64_t)((std::int64_t)k + 1023) << 52; double s; std::memcpy(&s, &bits, 8);
    return p * s;
}

// ------------------------------------------------------------------------------------------------ linear networks
// Nodes 0 .. NN-1 are solved for, NN .. NN+NK-1 are known voltages (sources, op-amp outputs of the stage before), kGround is 0 V.
// Every C, L and op-amp pole is one state, held as its companion current (or voltage), so a resistor may change between two samples and
// what is stored carries over. A port is a current leaving node a (and entering node b) into a device that is solved outside.
//   step:  y = open(u);  the devices give the port currents J;  close(J)
template <int NN, int NK, int NS, int NP, int NY>
class Net {
public:
    static constexpr int NI = NS + NK + NP;
    void begin(double T) { t_ = T; for (auto& r : m_) for (double& v : r) v = 0; nOp_ = 0; }
    void R(int a, int b, double r) { G(a, b, 1 / r); }
    void C(int s, int a, int b, double c) { kind_[s] = 0; g_[s] = 2 * c / t_; sa_[s] = a; sb_[s] = b; G(a, b, g_[s]); J(a, b, s); }
    void L(int s, int a, int b, double l) { kind_[s] = 1; g_[s] = t_ / (2 * l); sa_[s] = a; sb_[s] = b; G(a, b, g_[s]); J(a, b, s); }
    void port(int p, int a, int b = kGround) { if (a >= 0) m_[a][NN + NS + NK + p] -= 1; if (b >= 0) m_[b][NN + NS + NK + p] += 1; }
    // an op-amp whose output drives node o: ideal (its inputs are equal), or with its gain-bandwidth as state s
    void opamp(int o, int p, int n) { op_[nOp_++] = {o, p, n, -1, 0}; }
    void opamp(int s, int o, int p, int n, double gbw) { op_[nOp_++] = {o, p, n, s, kPi * gbw * t_}; kind_[s] = 2; g_[s] = 1; sa_[s] = o; sb_[s] = kGround; }
    void out(int y, int a, int b = kGround) { ya_[y] = a; yb_[y] = b; }
    void end() {
        for (int k = 0; k < nOp_; ++k) {
            const Op& q = op_[k]; double* r = m_[q.o]; for (int j = 0; j < NN + NI; ++j) r[j] = 0;
            const double w = q.s < 0 ? 1 : q.k;   // w (vp - vn) = 0, or vo - k (vp - vn) = state
            add(r, q.p, -w); add(r, q.n, w); if (q.s >= 0) { r[q.o] += 1; r[NN + q.s] += 1; }
        }
        for (int c = 0; c < NN; ++c) {
            int p = c; for (int i = c + 1; i < NN; ++i) if (std::abs(m_[i][c]) > std::abs(m_[p][c])) p = i;
            if (p != c) for (int j = c; j < NN + NI; ++j) std::swap(m_[p][j], m_[c][j]);
            const double d = 1 / m_[c][c]; for (int j = c + 1; j < NN + NI; ++j) m_[c][j] *= d;
            for (int i = 0; i < NN; ++i) { const double f = m_[i][c]; if (i == c || f == 0) continue; for (int j = c + 1; j < NN + NI; ++j) m_[i][j] -= f * m_[c][j]; }
        }
        for (int j = 0; j < NI; ++j) {
            for (int s = 0; s < NS; ++s) {
                const double v = volt(sa_[s], j) - volt(sb_[s], j), self = j == s ? 1 : 0;
                A_[j][s] = kind_[s] == 1 ? self - 2 * g_[s] * v : 2 * g_[s] * v - self;
            }
            for (int y = 0; y < NY; ++y) Y_[j][y] = volt(ya_[y], j) - volt(yb_[y], j);
        }
    }
    // the outputs with the ports open (kept until close)
    inline const double* open(const double* u) noexcept {
        for (int k = 0; k < NK; ++k) u_[k] = u[k];
        double y[NY] = {};
        for (int j = 0; j < NS; ++j) for (int i = 0; i < NY; ++i) y[i] += Y_[j][i] * x[j];
        for (int j = 0; j < NK; ++j) for (int i = 0; i < NY; ++i) y[i] += Y_[NS + j][i] * u_[j];
        for (int i = 0; i < NY; ++i) y_[i] = y[i];
        return y_;
    }
    // d(output y) / d(port current p)
    double z(int y, int p) const noexcept { return Y_[NS + NK + p][y]; }
    inline const double* close(const double* J) noexcept {
        double n[NS] = {};
        for (int j = 0; j < NS; ++j) for (int i = 0; i < NS; ++i) n[i] += A_[j][i] * x[j];
        for (int j = 0; j < NK; ++j) for (int i = 0; i < NS; ++i) n[i] += A_[NS + j][i] * u_[j];
        for (int j = 0; j < NP; ++j) { for (int i = 0; i < NS; ++i) n[i] += A_[NS + NK + j][i] * J[j]; for (int i = 0; i < NY; ++i) y_[i] += Y_[NS + NK + j][i] * J[j]; }
        for (int i = 0; i < NS; ++i) x[i] = n[i];
        return y_;
    }
    inline const double* step(const double* u) noexcept { static_assert(NP == 0); open(u); return close(nullptr); }
    // rest: after one step from x = 0 with a step of kDcStep, keep what the capacitors, coils and op-amps hold; rebuilt at the real step, take it up
    void keepRest() { for (int s = 0; s < NS; ++s) x[s] = kind_[s] != 0 ? 0.5 * x[s] : g_[s] > 0 ? x[s] / (2 * g_[s]) : 0; }   // (a part a switch leaves out is 0 F)
    void takeRest() { for (int s = 0; s < NS; ++s) if (kind_[s] == 0) x[s] *= g_[s]; }
    // output 1 with nothing stored and a port current J (the resting point's own search)
    double rest(const double* u, double J) const { double y = Y_[NS + NK][1] * J; for (int k = 0; k < NK; ++k) y += Y_[NS + k][1] * u[k]; return y; }
    void clear() { for (double& v : x) v = 0; }
    double x[NS > 0 ? NS : 1] = {};
private:
    struct Op { int o, p, n, s; double k; };
    void add(double* r, int n, double w) { if (n < 0) return; if (n < NN) r[n] += w; else r[NN + NS + n - NN] -= w; }
    void G(int a, int b, double g) {
        if (a >= 0 && a < NN) { add(m_[a], a, g); add(m_[a], b, -g); }
        if (b >= 0 && b < NN) { add(m_[b], b, g); add(m_[b], a, -g); }
    }
    void J(int a, int b, int s) { if (a >= 0 && a < NN) m_[a][NN + s] += 1; if (b >= 0 && b < NN) m_[b][NN + s] -= 1; }
    double volt(int n, int j) const { return n < 0 ? 0 : n < NN ? m_[n][NN + j] : (j == NS + n - NN ? 1 : 0); }
    double m_[NN][NN + NI], t_ = 0, g_[NS > 0 ? NS : 1] = {};
    int kind_[NS > 0 ? NS : 1] = {}, sa_[NS > 0 ? NS : 1] = {}, sb_[NS > 0 ? NS : 1] = {}, ya_[NY] = {}, yb_[NY] = {}, nOp_ = 0; Op op_[3];
    double A_[NI][NS > 0 ? NS : 1] = {}, Y_[NI][NY] = {}, u_[NK > 0 ? NK : 1] = {}, y_[NY] = {};
};
constexpr double kDcStep = 1e9;

// ------------------------------------------------------------------------------------------------ curves
// y(x) on [lo, hi], N cells, cubic Hermite from exact values and slopes, straight on beyond the ends
template <int N>
class Curve {
public:
    template <class F> void build(double lo, double hi, F&& f) {   // f(x, slope&) -> y
        lo_ = lo; s_ = N / (hi - lo); const double h = (hi - lo) / N; double m0, y0 = f(lo, m0);
        for (int i = 0; i < N; ++i) {
            double m1; const double y1 = f(lo + (i + 1) * h, m1), a = m0 * h, b = m1 * h;
            c_[i][0] = y0; c_[i][1] = a; c_[i][2] = 3 * (y1 - y0) - 2 * a - b; c_[i][3] = 2 * (y0 - y1) + a + b; y0 = y1; m0 = m1;
        }
        yLo_ = c_[0][0]; mLo_ = c_[0][1]; yHi_ = y0; mHi_ = m0 * h;
    }
    inline double operator()(double x) const noexcept { double d; return at(x, d); }
    inline double at(double x, double& d) const noexcept {
        const double t = (x - lo_) * s_;
        if (!(t > 0)) { d = mLo_ * s_; return yLo_ + mLo_ * t; }
        if (t >= N) { d = mHi_ * s_; return yHi_ + mHi_ * (t - N); }
        const int i = (int)t; const double f = t - i; const double* c = c_[i];
        d = (c[1] + f * (2 * c[2] + f * 3 * c[3])) * s_;
        return c[0] + f * (c[1] + f * (c[2] + f * c[3]));
    }
private:
    double c_[N][4], lo_ = 0, s_ = 1, yLo_ = 0, mLo_ = 0, yHi_ = 0, mHi_ = 0;
};

// a string of like and unlike diodes in series: the voltage across it at a current, and its slope
struct String {
    values::Diode a; int na; values::Diode b; int nb;
    double volts(double i, double& r) const {
        const double va = a.n * kVt, vb = b.n * kVt;
        r = na * (va / (i + a.is) + a.rs) + nb * (vb / (i + b.is) + b.rs);
        return na * (va * std::log1p(i / a.is) + i * a.rs) + nb * (vb * std::log1p(i / b.is) + i * b.rs);
    }
    // the current at a voltage (>= 0): Newton on the logarithm of the current
    double amps(double v, double& g) const {
        if (v <= 0) { double r; volts(0, r); g = 1 / r; return v * g; }
        double q = std::log(1e-12), r = 1;
        for (int k = 0; k < 200; ++k) { const double i = std::exp(q), e = volts(i, r) - v; const double d = std::clamp(e / (r * i), -2.0, 2.0); q -= d; if (std::abs(d) < 1e-13) break; }
        const double i = std::exp(q); volts(i, r); g = 1 / r; return i;
    }
};

// ------------------------------------------------------------------------------------------------ the J201 (ngspice's level 1)
// Beta (1 + Lambda |Vds|) (P(Vgs)^2 - P(Vgd)^2), P(v) = max(v - Vto, 0): cutoff, saturation, triode and reverse in one line
struct Channel { double i, ds, dd; };   // the current, d/dVgs (Vgd held), d/dVgd (Vgs held)
using FastJ201 = rootstock::dsp::FastParkerSkellern<values::J201Card>;
struct Junction { double i, g; };
// the device's curves: the channel (Rootstock's fast path for the measured card) and one gate junction, diffusion and recombination as ngspice
// has them (the recombination times ((1 - v/Vj)^2 + 0.005)^(M/2)), from 0 to 0.9 V. Built once, when the program loads.
struct J201Curves {
    FastJ201 ch; Curve<288> gate;
    J201Curves() {
        gate.build(0, 0.9, [](double v, double& g) {
            constexpr auto& q = values::J201; const double a = 1 / (q.n * kVt), b = 1 / (q.nr * kVt), e = std::exp(v * a), r = std::exp(v * b), t = 1 - v / q.vj, w = t * t + 0.005, k = std::pow(w, q.m / 2);
            g = q.is * a * e + q.isr * (b * r * k - (r - 1) * k * q.m * t / (q.vj * w)); return q.is * (e - 1) + q.isr * (r - 1) * k; });
    }
};
inline const J201Curves kJ201;
// between the terminals of the channel itself
inline Channel channel(double vgs, double vgd) noexcept { const auto e = kJ201.ch.eval(vgs, vgs - vgd); return {e.id, e.gm + e.gds, -e.gds}; }
// with the device's own ohm in the source and in the drain: one Newton step on the current, within 1e-6 of it
inline Channel channelOhms(double vgs, double vgd) noexcept { Channel c = channel(vgs, vgd); const double k = 1 / (1 + values::J201.rs * c.ds - values::J201.rd * c.dd); return {c.i * k, c.ds * k, c.dd * k}; }
inline Junction junction(double v) noexcept { if (v <= 0) return {0, 0}; double g; const double i = kJ201.gate.at(v, g); return {i, g}; }
constexpr double kGateOn = 1e-8;   // S: under this a junction doesn't bend the solution
// A Newton step of m volts leaves an error of about m^2 / (2 x 26 mV) where a gate conducts and m^2 / (2 x 0.2 V) where none does: these leave 2e-7 and 2e-6 V
constexpr double kStepOn = 1e-4, kStepOff = 1e-3;
// where a voltage goes next, by the parabola through its last three samples
struct Past { double p, pp; inline double next(double& v) noexcept { const double n = 3 * (v - p) + pp; pp = p; p = v; return n; } };
// a junction's voltage may not run up its exponential in one step
inline double limitJunction(double vNew, double vOld) noexcept {
    if (vNew > 0.5 && vNew - vOld > 2 * kVt) return vOld > 0.45 ? vOld + kVt * std::log1p((vNew - vOld) / kVt) : std::max(vOld, 0.5);
    return vNew;
}

// a channel's end may not run from fully on to cut off, or back, in one step: the share of a step from vOld to vNew that is safe. (Without it, a pick
// hard enough to push Clip's pair from triode to saturation between two inner samples sent Newton round in a circle, on - off - on, for ever.)
constexpr double kChannelStep = 0.5;
inline double channelStep(double vOld, double vNew) noexcept {
    const double d = vNew - vOld, a = std::abs(d); if (a <= kChannelStep) return 1;
    constexpr double off = values::J201Card::vto - 0.1; if (vOld < off && vNew < off) return 1;   // cut off all the way
    const double free = kChannelStep + (vOld < off ? off - vOld : 0); return a > free ? free / a : 1;
}

// the gate behind rg from vg0, the source behind rs from vs0, the drain behind rd from vd0
struct JfetStage {
    double vgs = -0.3, vgd = -10; Past ps{-0.3, -0.3}, pd{-10, -10}; int its = 0, unsolved = 0, restarts = 0, most = 60;   // most: the steps a solve may take (tests lower it)
    double id = 0, is = 0, ig = 0;   // into the drain, out of the source, into the gate
    void reset() { vgs = -0.3; vgd = -10; ps = {vgs, vgs}; pd = {vgd, vgd}; }
    inline void solve(double vg0, double rg, double vs0, double rs, double vd0, double rd) noexcept {
        double a = ps.next(vgs), b = pd.next(vgd);
        if (a > 0.5 && a > vgs) a = vgs;
        if (b > 0.5 && b > vgd) b = vgd;
        rs += values::J201.rs; rd += values::J201.rd; const double e1 = vg0 - vs0, e2 = vg0 - vd0;
        for (int k = 0;; ++k) {
            if (k == most) { a = ps.p; b = pd.p; ++unsolved; break; }   // no solution: the last sample's stands, voltages and currents
            if (k == 20) { a = std::min(e1, values::J201Card::vto); b = std::min(e2, values::J201Card::vto); ++restarts; }   // no solution yet: once more, about to conduct
            const Channel c = channel(a, b); const Junction s = junction(a), d = junction(b); const double g = rg * (s.i + d.i);
            const double f1 = a - e1 + g + rs * (c.i + s.i), f2 = b - e2 + g - rd * (c.i - d.i);
            const double a11 = 1 + rg * s.g + rs * (c.ds + s.g), a12 = rg * d.g + rs * c.dd, a21 = rg * s.g - rd * c.ds, a22 = 1 + rg * d.g - rd * (c.dd - d.g);
            const double q = 1 / (a11 * a22 - a12 * a21); double da = (a12 * f2 - a22 * f1) * q, db = (a21 * f1 - a11 * f2) * q;
            const double lim = std::min(channelStep(a, a + da), channelStep(b, b + db)); da *= lim; db *= lim;
            const double na = limitJunction(a + da, a), nb = limitJunction(b + db, b);
            da = na - a; db = nb - b; a = na; b = nb; ++its;
            const double m = std::max(std::abs(da), std::abs(db));
            if (m < kStepOn || (m < kStepOff && s.g + d.g < kGateOn)) {   // the currents follow the last step along the slopes just used
                id = c.i + c.ds * da + c.dd * db; const double js = s.i + s.g * da, jd = d.i + d.g * db; is = id + js; ig = js + jd; id -= jd; break;
            }
        }
        vgs = a; vgd = b;
    }
};

struct JfetPair {
    // node voltages: gates, joined sources, drains
    double g[2] = {0, 0}, s = 0.2, d[2] = {15, 15}; Past pg[2] = {}, ps{0.2, 0.2}, pd[2] = {{15, 15}, {15, 15}}; int its = 0, unsolved = 0, restarts = 0, most = 200;
    double ig = 0, is = 0, id[2] = {0, 0};   // into gate A, out of the sources, into the drains
    void reset() { *this = JfetPair(); }
    // g0/rg: gate A's and gate B's sources; s0/rs: the tail; d0/rd: the drains'
    inline void solve(double gA, double rgA, double gB, double rgB, double s0, double rs, double dA, double rdA, double dB, double rdB) noexcept {
        const double g0[2] = {gA, gB}, yg[2] = {1 / rgA, 1 / rgB}, d0[2] = {dA, dB}, yd[2] = {1 / rdA, 1 / rdB}, ys = 1 / rs;
        s = ps.next(s); for (int h = 0; h < 2; ++h) { g[h] = pg[h].next(g[h]); d[h] = pd[h].next(d[h]); }
        for (int h = 0; h < 2; ++h) if (g[h] - s > 0.5 || g[h] - d[h] > 0.5) { s = ps.p; for (int j = 0; j < 2; ++j) { g[j] = pg[j].p; d[j] = pd[j].p; } break; }
        for (int k = 0;; ++k) {
            if (k == most) { s = ps.p; for (int h = 0; h < 2; ++h) { g[h] = pg[h].p; d[h] = pd[h].p; } ++unsolved; return; }   // no solution: the last sample's stands, voltages and currents
            // no solution yet: once more from a point that always leads there, both devices about to conduct and their drains at rest
            if (k == 24) { s = std::max(g0[0], g0[1]) - values::J201Card::vto; for (int h = 0; h < 2; ++h) { g[h] = g0[h]; d[h] = d0[h]; } ++restarts; }
            // each half: its drain, then its gate, eliminated into the source's row
            double Fs = (s - s0) * ys, Ks = ys, cd[2], cg[2], fd[2], fg[2], ddS[2], ddG[2], dgS[2]; double lim = 1; Channel c[2]; Junction js[2], jd[2];
            for (int h = 0; h < 2; ++h) {
                c[h] = channelOhms(g[h] - s, g[h] - d[h]); js[h] = junction(g[h] - s); jd[h] = junction(g[h] - d[h]);
                const double kdd = yd[h] - c[h].dd + jd[h].g, kdg = c[h].ds + c[h].dd - jd[h].g, kds = -c[h].ds;
                fd[h] = (d[h] - d0[h]) * yd[h] + c[h].i - jd[h].i; cd[h] = 1 / kdd; ddG[h] = kdg; ddS[h] = kds;
                double kgg = yg[h] + js[h].g + jd[h].g, kgs = -js[h].g; const double kgd = -jd[h].g; fg[h] = (g[h] - g0[h]) * yg[h] + js[h].i + jd[h].i;
                double ksg = -(c[h].ds + c[h].dd) - js[h].g, kss = c[h].ds + js[h].g, f = -(c[h].i + js[h].i); const double ksd = c[h].dd;
                double r = kgd * cd[h]; kgg -= r * kdg; kgs -= r * kds; fg[h] -= r * fd[h];
                r = ksd * cd[h]; ksg -= r * kdg; kss -= r * kds; f -= r * fd[h];
                cg[h] = 1 / kgg; dgS[h] = kgs; r = ksg * cg[h]; kss -= r * kgs; f -= r * fg[h];
                Ks += kss; Fs += f;
            }
            const double ds = -Fs / Ks; double m = std::abs(ds), dg[2], dd[2]; bool on = false;
            for (int h = 0; h < 2; ++h) {
                dg[h] = -(fg[h] + dgS[h] * ds) * cg[h]; dd[h] = -(fd[h] + ddG[h] * dg[h] + ddS[h] * ds) * cd[h]; m = std::max(m, std::max(std::abs(dg[h]), std::abs(dd[h])));
                const double v1 = g[h] - s, n1 = v1 + dg[h] - ds, v2 = g[h] - d[h], n2 = v2 + dg[h] - dd[h];
                if (n1 > 0.5 && n1 > v1) lim = std::min(lim, (limitJunction(n1, v1) - v1) / (n1 - v1));
                if (n2 > 0.5 && n2 > v2) lim = std::min(lim, (limitJunction(n2, v2) - v2) / (n2 - v2));
                lim = std::min(lim, std::min(channelStep(v1, n1), channelStep(v2, n2)));
                on = on || js[h].g + jd[h].g > kGateOn;
            }
            const bool whole = lim == 1; if (k >= 60) lim *= 0.5;   // still none: half steps, which end a small circle
            s += lim * ds; for (int h = 0; h < 2; ++h) { g[h] += lim * dg[h]; d[h] += lim * dd[h]; }
            ++its;
            if (whole && (m < kStepOn || (m < kStepOff && !on))) break;
        }
        is = (s - s0) * ys; ig = (g0[0] - g[0]) * yg[0]; for (int h = 0; h < 2; ++h) id[h] = (d0[h] - d[h]) * yd[h];
    }
};
}  // namespace rickhouse::kit
