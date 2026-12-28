// SPDX-License-Identifier: AGPL-3.0-or-later
#pragma once
#include <juce_audio_processors/juce_audio_processors.h>
#include <juce_gui_basics/juce_gui_basics.h>
#include "PluginProcessor.h"

namespace rhui {

class KnobLook : public juce::LookAndFeel_V4 {
public:
    void drawRotarySlider(juce::Graphics&, int x, int y, int w, int h, float pos, float start, float end, juce::Slider&) override;
};

// Output: Mic or Line. A small two-way switch apart from the amp's controls; a click takes the other position
class OutputSwitch : public juce::Component, public juce::SettableTooltipClient {
public:
    std::function<int()> index; std::function<void(int)> onPick;
    void paint(juce::Graphics&) override;
    void mouseUp(const juce::MouseEvent& e) override;
    void mouseEnter(const juce::MouseEvent&) override { repaint(); }
    void mouseExit(const juce::MouseEvent&) override { repaint(); }
};

class Panel : public juce::Component, private juce::AudioProcessorValueTreeState::Listener, private juce::AsyncUpdater, private juce::Timer {
public:
    Panel(juce::AudioProcessorValueTreeState& state, std::atomic<float>* level);
    ~Panel() override;
    void paint(juce::Graphics&) override;
    void resized() override;
    void mouseEnter(const juce::MouseEvent& e) override;
    void mouseExit(const juce::MouseEvent& e) override;
    static constexpr int W = 900, H = 400;
    void setStill(double lamp) { still = true; glow = lamp; }   // for screenshots
private:
    struct Knob { juce::String id, label, help; std::unique_ptr<juce::Slider> s; std::unique_ptr<juce::AudioProcessorValueTreeState::SliderAttachment> a; };
    juce::AudioProcessorValueTreeState& apvts; std::atomic<float>* level; KnobLook look; std::vector<Knob> knobs; OutputSwitch out;
    juce::String help; juce::Image wood; double glow = 0; bool still = false;
    void buildWood();
    void parameterChanged(const juce::String&, float) override { triggerAsyncUpdate(); }
    void handleAsyncUpdate() override { repaint(); }
    void timerCallback() override;
};

}  // namespace rhui

class RickhouseEditor : public juce::AudioProcessorEditor {
public:
    explicit RickhouseEditor(RickhouseProcessor&);
    void resized() override { panel.setBounds(getLocalBounds()); }
    void paint(juce::Graphics& g) override { g.fillAll(juce::Colours::black); }
    rhui::Panel& getPanel() { return panel; }
private:
    rhui::Panel panel;
};
