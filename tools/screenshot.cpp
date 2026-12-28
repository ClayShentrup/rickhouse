// The plug-in's panel as a PNG (for the README and the page): rickhouse_screenshot out.png [scale] [lamp 0-1] [preset number]
// SPDX-License-Identifier: AGPL-3.0-or-later
#include <juce_gui_basics/juce_gui_basics.h>
#include "../source/PluginEditor.h"
int main(int argc, char** argv) {
    juce::ScopedJuceInitialiser_GUI gui;
    const juce::File out(juce::File::getCurrentWorkingDirectory().getChildFile(argc > 1 ? argv[1] : "screenshot.png")); const float scale = argc > 2 ? (float)std::atof(argv[2]) : 2.f;
    RickhouseProcessor proc; if (argc > 4) proc.setCurrentProgram(std::atoi(argv[4]) - 1);
    std::unique_ptr<juce::AudioProcessorEditor> ed(proc.createEditor()); if (auto* e = dynamic_cast<RickhouseEditor*>(ed.get())) e->getPanel().setStill(argc > 3 ? std::atof(argv[3]) : 0.6);
    const auto img = ed->createComponentSnapshot(ed->getLocalBounds(), true, scale); out.deleteFile(); juce::FileOutputStream os(out);
    if (!os.openedOk() || !juce::PNGImageFormat().writeImageToStream(img, os)) { std::printf("cannot write %s\n", out.getFileName().toRawUTF8()); return 1; }
    std::printf("wrote %s (%dx%d)\n", out.getFileName().toRawUTF8(), img.getWidth(), img.getHeight()); return 0;
}
