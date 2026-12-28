// rickhouse_cli in.f32 out.f32 RATE [k=v ...] [k@seconds=v ...] [block=N]     SPDX-License-Identifier: AGPL-3.0-or-later
// Mono 32-bit float in and out, no header. k: gain treble bass shade clip sag reverb master (0 to 10), involts (the jack's volts at
// full scale), trim (dB), output (0: Mic (classic), 1: Line), smooth (0: knobs jump), os (2, 4, 8, 16: the inner rate, tests), raw (1: the speaker's volts, no output scaling),
// evenclip (1: both of Clip's strings one LED, tests).
// k@s=v moves a knob, or output, at a block's start. tap=a,b,... (a build with RICKHOUSE_TAPS) writes those nodes instead of the output, interleaved, in volts.
// clip is a switch: a value between two positions stops the run. rickhouse_cli --presets prints the factory presets as JSON.
// Anything unknown or malformed stops the run with status 2. stderr: the settings as applied, unsolved=N (samples whose circuit equations ran out of steps),
// guard_trips=N (the output guard's resets and the unsolved samples together: either one is a fault). An unsolved sample also ends the run with status 3.
#include "../source/dsp/Rickhouse.h"
#include "../source/Presets.h"
#include <cstdio>
#include <cstdlib>
#include <map>
#include <memory>
#include <string>
#include <vector>
using namespace rickhouse;
#ifdef RICKHOUSE_OS   // the reference build: a higher inner rate throughout
static constexpr int kOs = RICKHOUSE_OS;
#else
static constexpr int kOs = 0;
#endif
[[noreturn]] static void stop(const std::string& m) { std::fprintf(stderr, "rickhouse_cli: %s\n", m.c_str()); std::exit(2); }
static double number(const std::string& s, const std::string& whole) { char* e; const double v = std::strtod(s.c_str(), &e); if (s.empty() || *e || !std::isfinite(v)) stop("not one number: \"" + whole + "\""); return v; }
int main(int argc, char** argv) {
    if (argc == 2 && std::string(argv[1]) == "--presets") {
        std::printf("["); const char* c = ""; for (const auto& p : presets()) { std::printf("%s\n{\"name\": \"%s\", \"knobs\": {\"gain\": %g, \"treble\": %g, \"bass\": %g, \"shade\": %g, \"clip\": %g, \"sag\": %g, \"reverb\": %g, \"master\": %g}}", c, p.name, p.gain, p.treble, p.bass, p.shade, p.clip, p.sag, p.reverb, p.master); c = ","; }
        std::printf("\n]\n"); return 0;
    }
    if (argc < 4) stop("in.f32 out.f32 rate [k=v] [k@seconds=v] [block=N]");
    auto e = std::make_unique<Engine>(); const double rate = number(argv[3], argv[3]); if (rate < 8000 || rate > 384000) stop("rate out of range: " + std::string(argv[3]));
    std::map<std::string, double*> knob = {{"gain", &e->target.gain}, {"treble", &e->target.treble}, {"bass", &e->target.bass}, {"shade", &e->target.shade}, {"clip", &e->target.clip}, {"sag", &e->target.sag}, {"reverb", &e->target.reverb}, {"master", &e->target.master}};
    double outDb = 0, output = 0, smooth = 1, os = kOs, raw = 0, block = 64, even = 0; std::map<std::string, double*> opt = {{"involts", &e->inputVolts}, {"trim", &outDb}, {"output", &output}, {"smooth", &smooth}, {"os", &os}, {"raw", &raw}, {"block", &block}, {"evenclip", &even}};
#ifdef RICKHOUSE_TAPS
    double late = 0; opt["lateloops"] = &late;   // 1: the two loops one inner sample later
#endif
    struct Move { double t; double* p; double v; }; std::vector<Move> moves;
    auto check = [&](const std::string& k, double& v, const std::string& a) { if (v < 0 || v > (k == "clip" ? values::kClipTop : 10)) stop("out of range: \"" + a + "\"");
        if (k == "clip" && v != std::round(v)) stop("clip is a switch of 12 positions, 0 to 11: \"" + a + "\""); };
#ifdef RICKHOUSE_TAPS
    std::vector<double Taps::*> taps;
    #define T(n) {#n, &Taps::n}
    std::map<std::string, double Taps::*> names = {T(g1), T(d1), T(b1), T(tw), T(g2f), T(d2), T(cp), T(gao), T(gja), T(s3), T(jo2), T(S1ai), T(S1o), T(S1c), T(cw), T(vdj), T(vg), T(vc), T(env), T(so), T(mx), T(mko), T(g4a), T(s4), T(d4b), T(pinp), T(po), T(spj), T(sk), T(dps), T(vps), T(vns), T(icoil), T(rdo), T(rro)};
#endif
    for (int i = 4; i < argc; ++i) {
        const std::string a = argv[i]; const auto q = a.find('='), at = a.find('@'); if (q == std::string::npos) stop("not a setting: \"" + a + "\"");
#ifdef RICKHOUSE_TAPS
        if (a.substr(0, q) == "tap") { std::string s = a.substr(4) + ","; for (size_t p; (p = s.find(',')) != std::string::npos; s.erase(0, p + 1)) { const auto n = s.substr(0, p); if (!names.count(n)) stop("no such node: " + n); taps.push_back(names[n]); } continue; }
#endif
        double val = number(a.substr(q + 1), a);
        if (at != std::string::npos && at < q) { const std::string k = a.substr(0, at); if (k == "output") { if (val != 0 && val != 1) stop("output is 0 (Mic) or 1 (Line)"); moves.push_back({number(a.substr(at + 1, q - at - 1), a), &output, val}); continue; }
            if (!knob.count(k)) stop("unknown knob: \"" + a + "\""); check(k, val, a); moves.push_back({number(a.substr(at + 1, q - at - 1), a), knob[k], val}); continue; }
        const std::string k = a.substr(0, q);
        if (knob.count(k)) { check(k, val, a); *knob[k] = val; } else if (opt.count(k)) *opt[k] = val; else stop("unknown setting: \"" + a + "\"");
    }
    if (output != 0 && output != 1) stop("output is 0 (Mic) or 1 (Line)");
    if (block < 1 || block != std::round(block)) stop("block must be a whole number");
    FILE* f = std::fopen(argv[1], "rb"); if (!f) stop(std::string("cannot read ") + argv[1]);
    std::fseek(f, 0, SEEK_END); const long bytes = std::ftell(f); std::rewind(f); if (bytes % 4) stop("not a 32-bit float file"); std::vector<float> x(bytes / 4); if (std::fread(x.data(), 4, x.size(), f) != x.size()) stop("short read"); std::fclose(f);
    std::fprintf(stderr, "applied:"); for (auto& [k, p] : knob) std::fprintf(stderr, " %s=%.17g", k.c_str(), *p); for (auto& [k, p] : opt) std::fprintf(stderr, " %s=%.17g", k.c_str(), *p); std::fprintf(stderr, " netlist=%s\n", values::kNetlist);
#ifdef RICKHOUSE_TAPS
    e->c.lateLoops = late != 0;
#endif
    e->c.evenStrings = even != 0; e->snap = smooth == 0; e->raw = raw != 0; e->output = (int)output; e->trimDb = outDb; e->prepare(rate, (int)os);
    std::vector<float> y; y.reserve(x.size()); const size_t B = (size_t)block;
    for (size_t i = 0; i < x.size(); ++i) {
        if (i % B == 0) for (auto& m : moves) if (m.p && i / rate >= m.t - 1e-9) { *m.p = m.v; m.p = nullptr; e->output = (int)output; }
        const double o = e->process(x[i]);
#ifdef RICKHOUSE_TAPS
        if (!taps.empty()) { for (auto n : taps) y.push_back((float)(e->taps[0].*n)); continue; }
#endif
        y.push_back((float)o);
    }
    for (auto& m : moves) if (m.p) std::fprintf(stderr, "note: a move at %g s is past the end\n", m.t);
    f = std::fopen(argv[2], "wb"); if (!f || std::fwrite(y.data(), 4, y.size(), f) != y.size() || std::fclose(f)) stop(std::string("cannot write ") + argv[2]);
    std::fprintf(stderr, "solves_per_sample=%.2f\nunsolved=%d\nguard_trips=%d\n", x.empty() ? 0.0 : e->c.solves / double(x.size() * e->oversampling()), e->c.unsolved(), e->guardTrips + e->c.unsolved()); return e->c.unsolved() ? 3 : 0;
}
