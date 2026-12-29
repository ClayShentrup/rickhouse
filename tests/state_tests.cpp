// The plug-in's own code, on the processor itself: its state, its presets, its blocks and channels. (The amp's tests are rickhouse_tests.cpp.)
// SPDX-License-Identifier: AGPL-3.0-or-later
#include <juce_gui_basics/juce_gui_basics.h>
#include "../source/PluginEditor.h"
#include "../source/Presets.h"

static int failures = 0;
static void check(bool ok, const char* name, double value = 0) { std::printf("  %s  %s (%.4g)\n", ok ? "pass" : "FAIL", name, value); failures += !ok; }
static const char* const kIds[] = {"gain", "treble", "bass", "shade", "clip", "sag", "reverb", "master", "output"};
static float get(RickhouseProcessor& p, const char* id) { return p.apvts.getRawParameterValue(id)->load(); }
static void set(RickhouseProcessor& p, const char* id, float v) { auto* r = p.apvts.getParameter(id); r->setValueNotifyingHost(r->convertTo0to1(v)); }
static juce::MemoryBlock save(RickhouseProcessor& p) { juce::MemoryBlock m; p.getStateInformation(m); return m; }
static void load(RickhouseProcessor& p, const juce::MemoryBlock& m) { p.setStateInformation(m.getData(), (int)m.getSize()); }
static double apart(RickhouseProcessor& a, RickhouseProcessor& b) { double w = 0; for (auto* id : kIds) w = std::max(w, (double)std::abs(get(a, id) - get(b, id))); return w; }

// a plucked note through the plug-in, in blocks of the sizes given, round and round
static std::vector<float> play(RickhouseProcessor& p, int channels, const std::vector<int>& blocks, int total, bool guitarOnTwo = false) {
    p.setPlayConfigDetails(channels, channels, 48000, 1024); p.prepareToPlay(48000, 1024); std::vector<float> y; juce::MidiBuffer midi; int at = 0;
    for (size_t b = 0; at < total; ++b) {
        const int n = std::min(blocks[b % blocks.size()], total - at); juce::AudioBuffer<float> buf(channels, n); buf.clear();
        for (int i = 0; i < n; ++i) { const double t = (at + i) / 48000.0; buf.setSample(guitarOnTwo ? 1 : 0, i, (float)(0.3 * std::exp(-3 * t) * std::sin(2 * 3.14159265358979 * 196 * t))); }
        p.processBlock(buf, midi); for (int i = 0; i < n; ++i) { y.push_back(buf.getSample(0, i)); if (channels == 2 && buf.getSample(1, i) != buf.getSample(0, i)) return {}; }
        at += n;
    }
    return y;
}
static double peak(const std::vector<float>& v) { double p = 0; for (float x : v) p = std::max(p, (double)std::abs(x)); return p; }

int main() {
    juce::ScopedJuceInitialiser_GUI gui;
    {
        RickhouseProcessor a, b; const float v[] = {4.637f, 2.37f, 5.56f, 7.1234f, 3.f, 8.8f, 1.25f, 9.9f, 1.f}; for (int i = 0; i < 9; ++i) set(a, kIds[i], v[i]);
        double off = 0; for (int i = 0; i < 9; ++i) off = std::max(off, (double)std::abs(get(a, kIds[i]) - v[i])); check(off < 2e-6, "the pots keep values between the panel's 0.1 steps", off);
        load(b, save(a)); check(apart(a, b) < 2e-6, "a state saved and opened: the same knobs", apart(a, b)); check(save(b) == save(b), "saved twice: the same bytes");
        { std::unique_ptr<juce::AudioProcessorEditor> e(b.createEditor()); } check(apart(a, b) < 2e-6, "opening the panel moves no knob", apart(a, b));
        juce::XmlElement x("Rickhouse"); auto* c = x.createNewChildElement("PARAM"); c->setAttribute("id", "gain"); c->setAttribute("value", 7.5); juce::MemoryBlock m; juce::AudioProcessor::copyXmlToBinary(x, m);
        load(a, m); RickhouseProcessor d; check(get(a, "gain") == 7.5f && get(a, "sag") == get(d, "sag") && get(a, "output") == get(d, "output"), "a knob the state lacks opens at its default, not where this one stood", get(a, "sag"));
        const auto before = save(a); a.setStateInformation("not a state", 11); check(save(a) == before, "a damaged state changes nothing");
    }
    {
        RickhouseProcessor a; set(a, "clip", 3.4f); check(get(a, "clip") == 3.f, "Clip stands at whole positions only", get(a, "clip"));
        check(a.getNumPrograms() == (int)rickhouse::presets().size(), "every preset is a program", a.getNumPrograms()); const auto& d = rickhouse::presets()[0]; RickhouseProcessor f;
        auto near = [](float x, double y) { return std::abs((double)x - y) < 1e-6; };
        check(near(get(f, "gain"), d.gain) && near(get(f, "treble"), d.treble) && near(get(f, "bass"), d.bass) && near(get(f, "shade"), d.shade) && near(get(f, "clip"), d.clip) && near(get(f, "sag"), d.sag) && near(get(f, "reverb"), d.reverb) && near(get(f, "master"), d.master), "the first preset is the defaults");
        set(a, "output", 1); a.setCurrentProgram(3); check(near(get(a, "gain"), rickhouse::presets()[3].gain) && get(a, "output") == 1.f, "a preset sets the amp and leaves Output alone"); RickhouseProcessor b; load(b, save(a)); check(b.getCurrentProgram() == 3, "the preset's number comes back with the state", b.getCurrentProgram());
    }
    {
        RickhouseProcessor a, b, c, d; const auto y = play(a, 2, {128}, 24000), z = play(b, 2, {1, 37, 1024, 64, 5}, 24000), m = play(c, 1, {512}, 24000), two = play(d, 2, {128}, 24000, true);
        check(!y.empty() && peak(y) > 0.01, "a note comes out, the same on both sides", peak(y)); check(a.getLatencySamples() == 12, "the host is told the converters' delay, samples", a.getLatencySamples()); check(y == z, "bit for bit the same at any block size"); check(y == m, "a mono track: the same sound"); check(peak(two) < 1e-3 * peak(y), "input 2 is not the guitar", peak(two));
        // the plug-in is the engine and nothing else (matching the APVTS float-rounded default parameter values)
        auto e = std::make_unique<rickhouse::Engine>(); e->target = {get(a, "gain"), get(a, "treble"), get(a, "bass"), get(a, "shade"), get(a, "clip"), get(a, "sag"), get(a, "reverb"), get(a, "master")}; e->prepare(48000); double worst = 0; for (int i = 0; i < 24000; ++i) { const double t = i / 48000.0; worst = std::max(worst, std::abs((double)y[(size_t)i] - (double)(float)e->process((double)(float)(0.3 * std::exp(-3 * t) * std::sin(2 * 3.14159265358979 * 196 * t))))); }
        check(worst == 0, "the plug-in's output is the engine's at its own defaults, bit for bit", worst);
    }
    // time: the host moves a track earlier by the delay it is told, so the bypassed signal must be exactly that late, at every rate; and a knob must not lead or lag the audio
    for (double rate : {8000.0, 44100.0, 48000.0, 96000.0, 192000.0, 384000.0}) for (int nin : {1, 2}) {
        RickhouseProcessor p; p.setPlayConfigDetails(nin, 2, rate, 256); p.prepareToPlay(rate, 256); const int late = p.getLatencySamples(); juce::MidiBuffer midi; juce::Random rnd(7);
        std::vector<float> in[2], out[2]; int bad = 0, at = 0; const int sizes[] = {1, 3, 256, 5, 64, 100};
        for (int b = 0; b < 60; ++b) {   // the amp and bypass by turns: bypass plays what came in `late` samples ago, also when that was before the switch
            const int n = sizes[b % 6]; const bool by = (b / 4) % 2 == 1; juce::AudioBuffer<float> buf(2, n); buf.clear();
            for (int i = 0; i < n; ++i) for (int c = 0; c < 2; ++c) { const float v = c < nin ? 0.1f * (rnd.nextFloat() - 0.5f) : 0.f; in[c].push_back(v); buf.setSample(c, i, v); }
            if (by) p.processBlockBypassed(buf, midi); else p.processBlock(buf, midi);
            if (by) for (int i = 0; i < n; ++i) for (int c = 0; c < 2; ++c) { const int k = at + i - late; bad += buf.getSample(c, i) != (k < 0 ? 0.f : in[c < nin ? c : 0][(size_t)k]); }
            at += n;
        }
        check(bad == 0, (juce::String("bypassed, the dry signal is as late as the host was told: ") + juce::String(rate, 0) + " Hz, " + juce::String(nin) + " in, samples late").toRawUTF8(), late);
    }
    {   // Master from 6 to 0 at a block's edge: nothing changes before it, and with the delay taken off the sound has fallen half way within 10 ms after it (the pots' own glide)
        const int edge = 24000, total = 36000; std::vector<float> y[2];
        for (int moved = 0; moved < 2; ++moved) { RickhouseProcessor p; p.setPlayConfigDetails(1, 1, 48000, 100); p.prepareToPlay(48000, 100); juce::MidiBuffer midi;
            for (int at = 0; at < total; at += 100) { if (moved && at == edge) set(p, "master", 0); juce::AudioBuffer<float> b(1, 100); for (int i = 0; i < 100; ++i) b.setSample(0, i, (float)(0.05 * std::sin(2 * 3.14159265358979 * 1000 * (at + i) / 48000.0))); p.processBlock(b, midi); for (int i = 0; i < 100; ++i) y[moved].push_back(b.getSample(0, i)); } }
        int first = 0; while (first < total && y[0][(size_t)first] == y[1][(size_t)first]) ++first;
        auto rms = [&](int m, int a) { double s = 0; for (int i = a; i < a + 48; ++i) s += (double)y[m][(size_t)i] * y[m][(size_t)i]; return std::sqrt(s / 48); }; int half = edge; while (half < total - 48 && rms(1, half) > 0.5 * rms(0, half)) ++half;
        const int late = 6; check(first >= edge && first <= edge + late + 2, "a knob moved at a block's edge: the first sample that changes, from the edge", first - edge);
        check(half + 24 - edge - late > 0 && half + 24 - edge - late < 480, "and the sound half way down, delay taken off, samples after the edge", half + 24 - edge - late);
    }
    std::printf("state_tests: %d failed\n", failures); return failures != 0;
}
