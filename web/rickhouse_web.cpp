// The browser build: the plug-in's engine (source/dsp/Rickhouse.h), unchanged, behind a small C API for WebAssembly. The page's AudioWorklet
// (docs/play/player/worklet.js) drives it; tools/web_parity.mjs holds it to the native renderer. Build: tools/build_web.sh.
// SPDX-License-Identifier: AGPL-3.0-or-later
#include "../source/dsp/Rickhouse.h"
#include <emscripten/emscripten.h>
#include <memory>
#include <vector>

namespace {
// parameter ids: the plug-in's order (source/PluginProcessor.cpp, createLayout), then the input's volts; the same as `params` in docs/play/amp.js
enum Id { GAIN, TREBLE, BASS, SHADE, CLIP, SAG, REVERB, MASTER, OUTPUT, INVOLTS, NPARAM };
constexpr int kMaxBlock = 4096;
struct Settings { double v[NPARAM] = {5, 6, 4, 5, 0, 2, 0, 6, 0, rickhouse::Engine::kInputVolts}; };
struct State { rickhouse::Engine e; Settings s; };
struct Amp {
    State now; double sr = 48000; bool dirty = false; std::vector<std::unique_ptr<State>> snaps; float in[kMaxBlock], l[kMaxBlock], r[kMaxBlock];
    void apply() {
        auto& t = now.e.target; const double* v = now.s.v; t.gain = v[GAIN]; t.treble = v[TREBLE]; t.bass = v[BASS]; t.shade = v[SHADE]; t.clip = v[CLIP]; t.sag = v[SAG]; t.reverb = v[REVERB]; t.master = v[MASTER];
        now.e.output = v[OUTPUT] < 0.5 ? rickhouse::Engine::MicClassic : rickhouse::Engine::Line; now.e.inputVolts = v[INVOLTS]; dirty = false;
    }
};
void copyState(State* to, const State& from) { std::destroy_at(to); std::construct_at(to, from); }   // in place: no new memory
}  // namespace

extern "C" {
EMSCRIPTEN_KEEPALIVE Amp* amp_create(double sampleRate) { auto* a = new Amp; a->sr = sampleRate; a->apply(); a->now.e.prepare(sampleRate); return a; }
EMSCRIPTEN_KEEPALIVE void amp_destroy(Amp* a) { delete a; }
// the whole state into a numbered slot and back: the buffered player renders ahead, and when a knob moves it goes back to the first chunk not yet
// played and renders on from there, which is what the engine playing live does when the knob moves at that sample
EMSCRIPTEN_KEEPALIVE void amp_snapshot(Amp* a, int slot) {
    if (slot < 0 || slot > 255) return;
    if ((int)a->snaps.size() <= slot) a->snaps.resize((size_t)slot + 1);
    auto& s = a->snaps[(size_t)slot]; if (!s) s = std::make_unique<State>(a->now); else copyState(s.get(), a->now);
}
EMSCRIPTEN_KEEPALIVE int amp_restore(Amp* a, int slot) {
    if (slot < 0 || slot >= (int)a->snaps.size() || !a->snaps[(size_t)slot]) return 0;
    copyState(&a->now, *a->snaps[(size_t)slot]); a->apply(); return 1;
}
// one control; applied at the next process call, once per block, as the plug-in applies its parameters. Not a number: ignored
EMSCRIPTEN_KEEPALIVE void amp_set_param(Amp* a, int id, double v) { if (id < 0 || id >= NPARAM || !(v == v)) return; a->now.s.v[id] = v; a->dirty = true; }
EMSCRIPTEN_KEEPALIVE void amp_prepare(Amp* a) { a->apply(); a->now.e.prepare(a->sr); }
// mono in, the same mono out on both sides (one amp, one speaker), n <= amp_max_block() samples
EMSCRIPTEN_KEEPALIVE void amp_process(Amp* a, const float* in, float* outL, float* outR, int n) {
    if (a->dirty) a->apply();
    a->now.e.process(in, outL, n); for (int i = 0; i < n; ++i) outR[i] = outL[i];
}
EMSCRIPTEN_KEEPALIVE float* amp_buffer(Amp* a, int which) { return which == 0 ? a->in : which == 1 ? a->l : a->r; }
EMSCRIPTEN_KEEPALIVE int amp_max_block() { return kMaxBlock; }
EMSCRIPTEN_KEEPALIVE int amp_latency(Amp* a) { return a->now.e.latencySamples(); }
EMSCRIPTEN_KEEPALIVE int amp_param_count() { return NPARAM; }
}
