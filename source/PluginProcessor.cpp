// SPDX-License-Identifier: AGPL-3.0-or-later
#include "PluginProcessor.h"
#include "PluginEditor.h"
#include "Presets.h"

static_assert(!rickhouse::Engine::kTaps, "the plug-in must not be built with RICKHOUSE_TAPS");

namespace {
constexpr const char* kKnobIds[8] = {"gain", "treble", "bass", "shade", "clip", "sag", "reverb", "master"};
}

RickhouseProcessor::RickhouseProcessor()
    : AudioProcessor(BusesProperties().withInput("Input", juce::AudioChannelSet::stereo(), true).withOutput("Output", juce::AudioChannelSet::stereo(), true)),
      apvts(*this, nullptr, "Rickhouse", createLayout()), engine(std::make_unique<rickhouse::Engine>()) {
    for (size_t i = 0; i < knob.size(); ++i) { knob[i] = apvts.getRawParameterValue(kKnobIds[i]); jassert(knob[i] != nullptr); }
    output = apvts.getRawParameterValue("output"); jassert(output != nullptr);
}

juce::AudioProcessorValueTreeState::ParameterLayout RickhouseProcessor::createLayout() {
    using namespace juce;
    AudioProcessorValueTreeState::ParameterLayout l;
    // the pots are continuous, shown to 0.1 (the panel's knobs step 0.1 when turned)
    auto knob = [&](const char* id, const char* name, float def) {
        l.add(std::make_unique<AudioParameterFloat>(ParameterID{id, 1}, name, NormalisableRange<float>(0.f, 10.f), def,
            AudioParameterFloatAttributes().withStringFromValueFunction([](float v, int) { return String(v, 1); })));
    };
    knob("gain", "Gain", 8.f);
    knob("treble", "Treble", 7.f);
    knob("bass", "Bass", 3.3f);
    knob("shade", "Shade", 5.f);
    l.add(std::make_unique<AudioParameterInt>(ParameterID{"clip", 1}, "Clip", 0, rickhouse::values::kClipTop, 0));   // a rotary switch of 12 positions
    knob("sag", "Sag", 3.f);
    knob("reverb", "Reverb", 0.f);
    knob("master", "Master", 5.3f);
    // what the listener hears it through, not a control of the amp: last, and apart on the panel
    l.add(std::make_unique<AudioParameterChoice>(ParameterID{"output", 1}, "Output", StringArray{"Mic", "Line"}, 0));
    return l;
}

void RickhouseProcessor::readParams() noexcept {
    auto& t = engine->target; double* const p[8] = {&t.gain, &t.treble, &t.bass, &t.shade, &t.clip, &t.sag, &t.reverb, &t.master};
    for (size_t i = 0; i < knob.size(); ++i) *p[i] = (double)knob[i]->load(std::memory_order_relaxed);
    engine->output = output->load(std::memory_order_relaxed) < 0.5f ? rickhouse::Engine::MicClassic : rickhouse::Engine::Line;
}

void RickhouseProcessor::prepareToPlay(double sampleRate, int) {
    readParams();
    engine->prepare(sampleRate); prepared = true;
    setLatencySamples(engine->latencySamples()); for (auto& d : dry) d.assign((size_t)engine->latencySamples(), 0.f); dryAt = 0;
    meterCoef = 1.0 - std::exp(-1.0 / (0.25 * sampleRate)); meter = 0;
}

bool RickhouseProcessor::isBusesLayoutSupported(const BusesLayout& layouts) const {
    const auto mono = juce::AudioChannelSet::mono(), stereo = juce::AudioChannelSet::stereo();
    const auto in = layouts.getMainInputChannelSet(), out = layouts.getMainOutputChannelSet();
    return (in == mono || in == stereo) && (out == mono || out == stereo);
}

void RickhouseProcessor::processBlock(juce::AudioBuffer<float>& buffer, juce::MidiBuffer&) {
    juce::ScopedNoDenormals noDenormals;
    const int n = buffer.getNumSamples(), nin = getTotalNumInputChannels(), nout = getTotalNumOutputChannels();
    if (!prepared || n == 0 || nout == 0) { buffer.clear(); return; }
    if (nin == 0) buffer.clear();
    keepDry(buffer, false);
    readParams();
    // one amp, one speaker: mono. The guitar is input channel 1 (averaging the channels would put a guitar on one side of a stereo track 6 dB low)
    float* const x = buffer.getWritePointer(0);
    engine->process(x, x, n);
    for (int i = 0; i < n; ++i) meter += meterCoef * (std::abs((double)x[i]) - meter);
    level.store((float)meter, std::memory_order_relaxed);
    for (int c = 1; c < nout; ++c) buffer.copyFrom(c, 0, x, n);
}

void RickhouseProcessor::keepDry(juce::AudioBuffer<float>& buffer, bool play) noexcept {
    const size_t len = dry[0].size(); if (len == 0) return;   // (384 kHz: no converters, nothing to wait for)
    const int n = buffer.getNumSamples(); size_t end = dryAt;
    for (int c = 0; c < juce::jmin(2, getTotalNumInputChannels(), buffer.getNumChannels()); ++c) {
        float* const x = buffer.getWritePointer(c); auto& d = dry[(size_t)c]; size_t at = dryAt;
        for (int i = 0; i < n; ++i) { const float late = d[at]; d[at] = x[i]; if (play) x[i] = late; if (++at == len) at = 0; }
        end = at;
    }
    dryAt = end;
}

void RickhouseProcessor::processBlockBypassed(juce::AudioBuffer<float>& buffer, juce::MidiBuffer&) {
    const int nin = getTotalNumInputChannels(), nout = getTotalNumOutputChannels();
    if (!prepared || nin == 0) { buffer.clear(); return; }
    keepDry(buffer, true);
    for (int c = nin; c < nout; ++c) buffer.copyFrom(c, 0, buffer, 0, 0, buffer.getNumSamples());   // mono in, stereo out: both sides, as the amp does
}

int RickhouseProcessor::getNumPrograms() { return (int)rickhouse::presets().size(); }
const juce::String RickhouseProcessor::getProgramName(int i) { return juce::isPositiveAndBelow(i, getNumPrograms()) ? rickhouse::presets()[(size_t)i].name : ""; }
void RickhouseProcessor::setCurrentProgram(int i) {
    if (!juce::isPositiveAndBelow(i, getNumPrograms())) return;
    program = i; const auto& p = rickhouse::presets()[(size_t)i]; const double v[8] = {p.gain, p.treble, p.bass, p.shade, p.clip, p.sag, p.reverb, p.master};
    for (size_t k = 0; k < 8; ++k) if (auto* prm = apvts.getParameter(kKnobIds[k])) prm->setValueNotifyingHost(prm->convertTo0to1((float)v[k]));
}

juce::AudioProcessorEditor* RickhouseProcessor::createEditor() { return new RickhouseEditor(*this); }

void RickhouseProcessor::getStateInformation(juce::MemoryBlock& destData) {
    auto s = apvts.copyState(); s.setProperty("program", program, nullptr);
    if (auto xml = s.createXml()) { xml->setAttribute("version", "1.0"); copyXmlToBinary(*xml, destData); }
}
void RickhouseProcessor::setStateInformation(const void* data, int sizeInBytes) {
    auto xml = getXmlFromBinary(data, sizeInBytes);
    if (!xml || !xml->hasTagName(apvts.state.getType())) return;
    auto tree = juce::ValueTree::fromXml(*xml); tree.removeProperty("version", nullptr);
    program = juce::jlimit(0, getNumPrograms() - 1, (int)tree.getProperty("program", 0)); tree.removeProperty("program", nullptr);
    // a parameter the state lacks takes its default (replaceState alone would leave it where this instance had it)
    for (auto* p : getParameters())
        if (auto* rp = dynamic_cast<juce::RangedAudioParameter*>(p)) {
            const auto id = rp->getParameterID(); bool found = false;
            for (auto c : tree) found = found || (c.getProperty("id").toString() == id && c.hasProperty("value"));
            if (!found) { juce::ValueTree c("PARAM"); c.setProperty("id", id, nullptr); c.setProperty("value", rp->convertFrom0to1(rp->getDefaultValue()), nullptr); tree.appendChild(c, nullptr); }
        }
    apvts.replaceState(tree);
    // replaceState skips a parameter whose rounded value already matches, so every stored value is written back
    for (auto* p : getParameters())
        if (auto* rp = dynamic_cast<juce::RangedAudioParameter*>(p))
            if (auto* v = apvts.getRawParameterValue(rp->getParameterID())) rp->setValueNotifyingHost(rp->convertTo0to1(v->load()));
}

#ifndef RICKHOUSE_NO_PLUGIN_ENTRY
juce::AudioProcessor* JUCE_CALLTYPE createPluginFilter() { return new RickhouseProcessor(); }
#endif
