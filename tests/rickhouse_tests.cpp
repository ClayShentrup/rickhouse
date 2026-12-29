// The engine's own tests: every sample rate, rest, blocks, moving knobs, bad input. SPDX-License-Identifier: AGPL-3.0-or-later
#include "../source/dsp/Rickhouse.h"
#include <cstdio>
#include <memory>
#include <vector>
using namespace rickhouse;
static int failures = 0;
static void check(bool ok, const char* what, double got) { std::printf("%s  %-66s %.6g\n", ok ? "PASS" : "FAIL", what, got); failures += !ok; }
static std::unique_ptr<Engine> amp(double fs, const Params& p = {}) { auto e = std::make_unique<Engine>(); e->target = p; e->output = Engine::Line; e->prepare(fs); return e; }
static double pluck(double t) { return 0.25 * std::exp(-2.5 * t) * (std::sin(2 * kit::kPi * 196 * t) + 0.5 * std::sin(2 * kit::kPi * 392 * t) + 0.3 * std::sin(2 * kit::kPi * 588 * t)); }
static double rms(Engine& e, double fs, double secs) { double s = 0; const int n = (int)(fs * secs); for (int i = 0; i < n; ++i) { const double y = e.process(pluck(i / fs)); s += y * y; } return std::sqrt(s / n); }
int main() {
    const Params hot{10, 10, 10, 10, 10, 10, 0, 10};   // (Reverb has its own test)
    { auto e = amp(48000); double m = 0; for (int i = 0; i < 24000; ++i) m = std::max(m, std::abs(e->process(0)) * Engine::kFullScaleVolts); check(m < 1e-3, "silence at the defaults: the speaker's largest volts", m); }
    const double ref = rms(*amp(48000), 48000, 0.5), refHot = rms(*amp(48000, hot), 48000, 0.5);
    check(ref > 0.02, "a pluck at the defaults comes through", ref);
    for (double fs : {8000., 11025., 22050., 32000., 44100., 88200., 96000., 176400., 192000.}) {
        auto a = amp(fs), b = amp(fs, hot); const double d = 20 * std::log10(rms(*a, fs, 0.5) / ref), h = 20 * std::log10(rms(*b, fs, 0.5) / refHot); char s[96];
        const double tol = fs < 20000 ? 0.1 : 0.02; std::snprintf(s, sizeof s, "%g Hz against 48 kHz, defaults, dB", fs); check(std::abs(d) < tol && a->guardTrips == 0, s, d);
        std::snprintf(s, sizeof s, "%g Hz against 48 kHz, every knob at 10, dB", fs); check(std::abs(h) < (fs < 20000 ? 0.6 : 0.03) && b->guardTrips == 0, s, h);
    }
    // the spring tank at every host rate: the tail of a sweep from 80 Hz to 4 kHz
    { double at48 = 0; for (double fs : {48000., 22050., 32000., 44100., 88200., 96000., 176400., 192000.}) {
        double t[2]; for (int w = 0; w < 2; ++w) { Params p; p.reverb = 10 * w; p.sag = 0; auto e = amp(fs, p); double s = 0;
            for (int i = 0; i < (int)(1.5 * fs); ++i) { const double q = i / fs, y = e->process(q < 0.25 ? 0.02 * std::sin(2 * kit::kPi * q * (80 + 7840 * q)) : 0.0); if (q > 0.4) s += y * y; }
            t[w] = std::sqrt(s / (1.1 * fs)); }
        if (fs == 48000) { at48 = t[1]; check(t[1] > 100 * t[0], "Reverb 10's tail over Reverb 0's, times", t[1] / (t[0] + 1e-30)); continue; }
        char s[96]; std::snprintf(s, sizeof s, "%g Hz against 48 kHz, the reverb's tail, dB", fs); const double d = 20 * std::log10(t[1] / at48); check(std::abs(d) < 0.3, s, d); } }
    // Clip's switch while a low note rings: what the step adds above 4 kHz stays under the note
    { double worst = 0; for (int from = 0; from < 11; ++from) for (int to : {from - 1, from + 1}) {
        if (to < 0 || to > 10) continue;
        Params p; p.clip = from; auto a = amp(48000, p), b = amp(48000, p); double z = 0, zz = 0, m = 0, top = 0;
        for (int i = 0; i < 14400; ++i) { if (i == 9600) b->target.clip = to; const double x = 0.05 * std::sin(2 * kit::kPi * 82.4 * i / 48000), u = a->process(x), y = b->process(x), d = y - 2 * z + zz; top = std::max(top, std::abs(u)); zz = z; z = y; if (i >= 9600) m = std::max(m, std::abs(d)); }
        worst = std::max(worst, m / top); }
      check(worst < 0.02, "Clip's switch, any step: largest bend against the note's peak", worst); }
    // every knob thrown about, and input that isn't a signal
    { auto e = amp(48000); unsigned r = 1; auto rnd = [&] { r = r * 1664525u + 1013904223u; return (r >> 8) / 16777216.0; }; double m = 0;
      for (int i = 0; i < 96000; ++i) { if (i % 512 == 0) e->target = {10 * rnd(), 10 * rnd(), 10 * rnd(), 10 * rnd(), std::round(10 * rnd()), 10 * rnd(), 10 * rnd(), 10 * rnd()}; m = std::max(m, std::abs(e->process(2 * pluck((i % 24000) / 48000.0)))); }
      check(e->guardTrips == 0 && m < 1, "knobs thrown about: the largest output, guard never trips", m);
      e->process(NAN); e->process(INFINITY); e->process(1e30); double y = 0; for (int i = 0; i < 48000; ++i) y = e->process(0); check(std::isfinite(y) && std::abs(y) < 0.01, "after NaN, infinity and 1e30: back at rest", y); }
    // every sample's equations are solved: picks that start between two samples, at full scale, at the settings that drive each pair of J201 hardest
    { int un = 0; for (const Params& p : {Params{9, 10, 4, 5, 0, 2, 0, 4}, Params{10, 10, 10, 0, 0, 0, 0, 10}, hot, Params{10, 0, 0, 0, 3, 10, 0, 10}, Params{}}) {
        auto e = amp(48000, p); for (int i = 0; i < 48000; ++i) { const int n = i % 4800; const double t = n / 48000.0; e->process((i / 4800 % 2 ? -1 : 1) * std::exp(-6 * t) * std::cos(2 * kit::kPi * (82.4 + 40 * (i / 4800)) * t)); }
        un += e->c.unsolved() + e->guardTrips; }
      check(un == 0, "picks with a hard edge at full scale: samples left unsolved", un); }
    // the same with plucked strings (a noise burst going round a delay line, a new pick every 0.6 s that cuts the last one off), Gain 7 to 10 and Clip 0 to 10, every other one clipped at the input
    { int un = 0; unsigned r = 3; auto rnd = [&] { r = r * 1664525u + 1013904223u; return (r >> 8) / 8388608.0 - 1; }; std::vector<double> buf(700);
      for (int s = 0; s < 12; ++s) { Params p{7 + s % 4 * 1.0, s & 1 ? 10. : 6., s & 2 ? 10. : 0., s & 4 ? 10. : 0., s < 6 ? 0. : s - 1., s % 3 * 5., 0, s & 1 ? 10. : 4.}; auto e = amp(48000, p); size_t N = 0, k = 0;
        for (int i = 0; i < 28800 * 4; ++i) { const int n = i % 28800; if (n == 0) { N = (size_t)(48000 / (82.41 * std::pow(2, (i / 28800) * 7 / 12.0))); k = 0; for (size_t j = 0; j < N; ++j) buf[j] = rnd(); }
            const double v = buf[k], w = buf[(k + 1) % N]; buf[k] = 0.4998 * (v + w); k = (k + 1) % N; e->process((s & 1 ? v : std::clamp(4 * v, -1.0, 1.0)) * std::min(1.0, n / 96.0)); }
        un += e->c.unsolved() + e->guardTrips; }
      check(un == 0, "plucked strings at full scale, high Gain: samples left unsolved", un); }
    // a solve that runs out of steps keeps the last sample's value and the amp plays on: steps cut to 2 for half a second of hard picks, then given back
    { Params p{9, 10, 5, 5, 6, 5, 0, 6}; auto e = amp(48000, p); auto f = amp(48000, p); double top = 0, d[5] = {}; int cut = 0, after = 0; bool ok = true;
      for (int i = 0; i < 48000 * 5; ++i) { const double t = i / 48000.0, v = (std::fmod(t, 0.25) < 0.15 ? 1.0 : 0.0) * (std::fmod(t * 220, 1.0) < 0.5 ? 0.9 : -0.9);
          if (i == 24000) e->c.limitSteps(2); if (i == 48000) { cut = e->c.unsolved(); e->c.limitSteps(200); }
          const double y = e->process(v), z = f->process(v); ok = ok && std::isfinite(y); top = std::max(top, std::abs(y));
          d[i / 48000] += (y - z) * (y - z); }
      after = e->c.unsolved() - cut;
      check(ok && cut > 1000 && top < 1, "solves cut short: finite and under full scale, peak", top); check(e->guardTrips == 0, "the same: guard resets", e->guardTrips);
      check(after == 0, "the same: unsolved once the steps are back", after); // (what is left is Q2's source capacitor settling, about 8 dB a second: anything that stays would show as a slower fall)
      const double f1 = 10 * std::log10(d[2] / d[3]), f2 = 10 * std::log10(d[3] / d[4]); check(std::min(f1, f2) > 6, "the same: the trace it leaves dies away, dB a second", std::min(f1, f2)); }
    // no network state wanders off while the sound repeats: a second of one note against four seconds later
    { double worst = 0; for (int q : {0, 1, 4, 7, 10}) { Params p{9, 6, 4, 5, (double)q, 2, 0, 6}; auto e = amp(48000, p); double a = 0, b = 0;
          for (int i = 0; i < 48000 * 6; ++i) { e->process(0.8 * std::sin(2 * kit::kPi * 220 * i / 48000.0)); const double m = e->c.largestState(); if (i >= 48000 && i < 96000) a = std::max(a, m); if (i >= 240000) b = std::max(b, m); }
          worst = std::max(worst, b / a); }
      check(worst < 1.02, "a held note: the networks' largest state, 4 s later over now", worst); }
    // the converters' delay is the one reported, to a host sample: a tone up and down, its phase against the input's
    for (double fs : {8000., 16000., 22050., 48000.}) { rickhouse::Converters c; const int os = 16; c.prepare(fs, os); const double w = 0.02; double u[rs::kMaxOversampling], a = 0, b = 0;
      for (int i = 0; i < 2000 + 3142; ++i) { c.up(std::sin(w * i), u); const double y = c.down(u); if (i >= 2000) { a += y * std::sin(w * i); b -= y * std::cos(w * i); } }
      char n[96]; const double late = std::atan2(b, a) / w; std::snprintf(n, sizeof n, "%g Hz: converters report %d samples of delay; measured", fs, c.latency());
      check(std::abs(late - c.latency()) < 0.6, n, late); }
    // the wet meets the dry as in the circuit: the dry's wait ahead of the mixer against a 1 kHz tone through the converters around the tank, in microseconds
    for (double fs : {8000., 22050., 44100., 48000., 96000., 192000.}) { Engine e; e.prepare(fs); const int os = rs::supportedFactor((int)std::ceil(Engine::kInnerRate / fs - 1e-6)); const double fi = fs * os; int up = 1; while (up < rs::kMaxOversampling && fi / (2 * up) >= 40000) up *= 2;
      rs::Downsampler d; rs::Upsampler u; d.prepare(up); u.prepare(up); const double w = 2 * kit::kPi * 1000 / fi; double coil[rs::kMaxOversampling] = {}, wet[rs::kMaxOversampling] = {}, a = 0, b = 0; int at = 0; const int n0 = (int)(fi / 100), n1 = n0 + (int)(fi / 100);
      for (int i = 0; i < n1; ++i) { if (i >= n0) { a += wet[at] * std::sin(w * i); b -= wet[at] * std::cos(w * i); } coil[at] = std::sin(w * i); if (++at == up) { at = 0; u.process(d.process(coil), wet); } }
      const double late = std::atan2(b, a) / w; char n[96]; std::snprintf(n, sizeof n, "%g Hz: the wet's converters against the dry's wait, us", fs); check(std::abs(late - e.c.wetLate) / fi < 4e-6, n, (late - e.c.wetLate) / fi * 1e6); }
    // every position of Clip starts and plays (a part a position leaves out is 0 F)
    { double least = 1e9; int trips = 0; for (int q = 0; q <= values::kClipTop; ++q) { Params p; p.clip = q; auto e = amp(48000, p); const double r = rms(*e, 48000, 0.5); least = std::min(least, std::isfinite(r) ? r : 0.0); trips += e->guardTrips + e->c.unsolved(); }
      check(least > 1e-3 && trips == 0, "Clip's 12 positions each play, the quietest's rms", least); }
    // the loudest settings a search found, picked at full scale: neither output reaches digital full scale
    { double m[2] = {0, 0}; for (int o = 0; o < 2; ++o) for (const Params& p : {Params{10, 0, 7.5, 2.5, 1, 0, 10, 10}, Params{10, 2.5, 7.5, 0, 10, 0, 0, 10}, Params{7.5, 2.5, 10, 10, 0, 0, 10, 10}}) {
        auto e = amp(48000, p); e->output = o; e->prepare(48000); for (int i = 0; i < 96000; ++i) { const double t = (i % 9600) / 48000.0, w = 2 * kit::kPi * 82.41 * std::pow(2, (i / 9600) * 0.25) * t; m[o] = std::max(m[o], std::abs(e->process(std::exp(-5 * t) * std::cos(w)))); } }
      check(m[Engine::MicClassic] < 0.95, "full-scale picks at the loudest settings, Mic: peak", m[Engine::MicClassic]); check(m[Engine::Line] < 0.95, "full-scale picks at the loudest settings, Line: peak", m[Engine::Line]); }
    // the J201 solvers from anywhere: random circuits, their inputs jumping at random; every solve ends, and its source current balances
    { unsigned r = 7; auto rnd = [&](double a, double b) { r = r * 1664525u + 1013904223u; return a + (b - a) * ((r >> 8) / 16777216.0); }; int un = 0; double off = 0;
      for (int n = 0; n < 1500; ++n) { kit::JfetPair p; kit::JfetStage q; const double rg = 100 * std::pow(3000, rnd(0, 1)), s0 = rnd(-16, -5), rs = 3000 * std::pow(33, rnd(0, 1)), ra = 5000 * std::pow(40, rnd(0, 1)), rb = 5000 * std::pow(40, rnd(0, 1)), a = 0.1 * std::pow(140, rnd(0, 1));
        for (int k = 0; k < 60; ++k) { const double g = rnd(-a, a), d = rnd(10, 23); p.solve(g, rg, 0, 1e4, s0, rs, d, ra, 22, rb); q.solve(g, rg, 0.4, rs / 20, d, ra);
            double i = 0; for (int h = 0; h < 2; ++h) i += kit::channelOhms(p.g[h] - p.s, p.g[h] - p.d[h]).i + kit::junction(p.g[h] - p.s).i; off = std::max(off, std::abs(i - p.is) * 1e6); }
        un += p.unsolved + q.unsolved; }
      check(un == 0, "J201 pairs and stages, 90000 jumps in 1500 random circuits: left unsolved", un); check(off < 0.05, "the same: largest error of the sources' current, uA", off); }
    std::printf("rickhouse_tests: %d failed\n", failures); return failures != 0;
}
