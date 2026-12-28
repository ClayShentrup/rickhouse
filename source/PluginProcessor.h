// SPDX-License-Identifier: AGPL-3.0-or-later
#pragma once
#include <juce_audio_processors/juce_audio_processors.h>
#include <algorithm>
#include <array>
#include <atomic>
#include <memory>
#include <vector>
#include "dsp/Rickhouse.h"

class RickhouseProcessor : public juce::AudioProcessor {
public:
    RickhouseProcessor();
    void prepareToPlay(double sampleRate, int samplesPerBlock) override;
    void releaseResources() override {}
    bool isBusesLayoutSupported(const BusesLayout& layouts) const override;
    void processBlock(juce::AudioBuffer<float>&, juce::MidiBuffer&) override;
    void processBlockBypassed(juce::AudioBuffer<float>&, juce::MidiBuffer&) override;   // the dry signal, as late as the host was told the amp is
    void reset() override { if (prepared) engine->reset(); for (auto& d : dry) std::fill(d.begin(), d.end(), 0.f); }

    juce::AudioProcessorEditor* createEditor() override;
    bool hasEditor() const override { return true; }
    const juce::String getName() const override { return "Rickhouse"; }
    bool acceptsMidi() const override { return false; }
    bool producesMidi() const override { return false; }
    bool isMidiEffect() const override { return false; }
    double getTailLengthSeconds() const override { return 5.0; }   // the spring, 60 dB down and more

    int getNumPrograms() override;
    int getCurrentProgram() override { return program; }
    void setCurrentProgram(int) override;
    const juce::String getProgramName(int) override;
    void changeProgramName(int, const juce::String&) override {}
    void getStateInformation(juce::MemoryBlock& destData) override;
    void setStateInformation(const void* data, int sizeInBytes) override;

    juce::AudioProcessorValueTreeState apvts;
    static juce::AudioProcessorValueTreeState::ParameterLayout createLayout();
    std::atomic<float> level{0.f};   // the smoothed output level, for the panel's lamp

private:
    std::unique_ptr<rickhouse::Engine> engine;   // on the heap: it holds its tables
    std::array<std::atomic<float>*, 8> knob{}; std::atomic<float>* output = nullptr;   // looked up once: a lookup by name allocates
    bool prepared = false; int program = 0; double meter = 0, meterCoef = 0.001;
    std::array<std::vector<float>, 2> dry; size_t dryAt = 0;   // the last latencySamples() of each input, kept while the amp plays too: switching to bypass drops nothing
    void keepDry(juce::AudioBuffer<float>&, bool play) noexcept;
    void readParams() noexcept;
    JUCE_DECLARE_NON_COPYABLE_WITH_LEAK_DETECTOR(RickhouseProcessor)
};
