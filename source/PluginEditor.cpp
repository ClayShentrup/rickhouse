// The panel: charred oak, a stamped barrel-head name, brass knobs and one amber lamp that follows the playing. All drawn here, no pictures or fonts.
// SPDX-License-Identifier: AGPL-3.0-or-later
#include "PluginEditor.h"

namespace rhui {
namespace {
const juce::Colour kChar{0xff17100b}, kOak{0xff3a2415}, kOakHi{0xff5a3a21}, kAmber{0xffe39a3b}, kAmberHi{0xffffd28a}, kBrass{0xffb98a45}, kBrassLo{0xff5e4320}, kCream{0xfff1e3c8}, kDust{0xffb09a7c};
juce::Font serif(float h, int style = juce::Font::plain) { return juce::Font(juce::FontOptions(juce::Font::getDefaultSerifFontName(), h, style)); }
juce::Font sans(float h, bool bold = false) { return juce::Font(juce::FontOptions(h, bold ? juce::Font::bold : juce::Font::plain)); }
void spaced(juce::Graphics& g, const juce::String& s, juce::Rectangle<float> r, juce::Justification j, float gap) {
    const auto f = g.getCurrentFont(); float w = -gap; for (auto c : s) w += juce::GlyphArrangement::getStringWidth(f, juce::String::charToString(c)) + gap;
    float x = j.testFlags(juce::Justification::horizontallyCentred) ? r.getCentreX() - w / 2 : j.testFlags(juce::Justification::right) ? r.getRight() - w : r.getX();
    for (auto c : s) { const auto t = juce::String::charToString(c); g.drawText(t, juce::Rectangle<float>(x, r.getY(), 60, r.getHeight()), juce::Justification::centredLeft, false); x += juce::GlyphArrangement::getStringWidth(f, t) + gap; }
}
constexpr int kKnobY = 208, kHelpTop = 318;
const char* const kIdle = "Point at anything to read what it does.";
}  // namespace

void KnobLook::drawRotarySlider(juce::Graphics& g, int x, int y, int w, int h, float pos, float start, float end, juce::Slider& s) {
    const auto b = juce::Rectangle<int>(x, y, w, h).toFloat().reduced(11); const float r = juce::jmin(b.getWidth(), b.getHeight()) / 2, cx = b.getCentreX(), cy = b.getCentreY(), ang = start + pos * (end - start);
    // the scale: a mark at each number; a switch's positions are dots
    const bool stepped = s.getInterval() >= 1;
    for (int i = 0; i <= 10; ++i) {
        const float a = start + (float)i / 10 * (end - start), sn = std::sin(a), cs = -std::cos(a); const bool lit = (float)i / 10 <= pos + 1e-4f;
        g.setColour(lit ? kAmber : kDust.withAlpha(0.45f));
        if (stepped) g.fillEllipse(cx + (r + 7) * sn - 1.9f, cy + (r + 7) * cs - 1.9f, 3.8f, 3.8f);
        else g.drawLine(cx + (r + 4) * sn, cy + (r + 4) * cs, cx + (r + (i % 5 == 0 ? 10.f : 8.f)) * sn, cy + (r + (i % 5 == 0 ? 10.f : 8.f)) * cs, 1.5f);
    }
    g.setColour(juce::Colours::black.withAlpha(0.5f)); g.fillEllipse(cx - r + 1, cy - r + 4, 2 * r, 2 * r);
    juce::ColourGradient rim(kBrass.brighter(0.5f), cx - r, cy - r, kBrassLo, cx + r, cy + r, false); g.setGradientFill(rim); g.fillEllipse(cx - r, cy - r, 2 * r, 2 * r);
    const float q = r - 4; juce::ColourGradient cap(kOakHi, cx - q * 0.5f, cy - q * 0.6f, kChar, cx + q * 0.7f, cy + q * 0.9f, true); g.setGradientFill(cap); g.fillEllipse(cx - q, cy - q, 2 * q, 2 * q);
    g.setColour(kAmberHi); g.drawLine(cx + q * 0.35f * std::sin(ang), cy - q * 0.35f * std::cos(ang), cx + q * 0.92f * std::sin(ang), cy - q * 0.92f * std::cos(ang), 2.8f);
}

void OutputSwitch::paint(juce::Graphics& g) {
    auto b = getLocalBounds().toFloat().reduced(1); const int i = index ? index() : 0; const float half = b.getWidth() / 2;
    g.setColour(kChar.withAlpha(0.7f)); g.fillRoundedRectangle(b, 5);
    g.setColour(kAmber.withAlpha(isMouseOver() ? 0.95f : 0.8f)); g.fillRoundedRectangle(b.withWidth(half).translated(i ? half : 0, 0).reduced(2), 4);
    g.setColour(kBrass.withAlpha(0.8f)); g.drawRoundedRectangle(b, 5, 1);
    g.setFont(sans(12, true));
    for (int k = 0; k < 2; ++k) { g.setColour(k == i ? kChar : kDust); g.drawText(k ? "LINE" : "MIC", b.withWidth(half).translated(k ? half : 0, 0), juce::Justification::centred); }
}
void OutputSwitch::mouseUp(const juce::MouseEvent& e) { if (e.mouseWasClicked() && onPick) { onPick(index && index() ? 0 : 1); repaint(); } }

Panel::Panel(juce::AudioProcessorValueTreeState& state, std::atomic<float>* lvl) : apvts(state), level(lvl), help(kIdle) {
    struct Def { const char* id; const char* label; const char* help; };
    const Def defs[] = {
        {"gain", "GAIN", "Gain: how hard the JFET stages are driven. Low, it stays clean however you pick; around 8 it's clean when you play lightly and gritty when you dig in; at the top, it roars."},
        {"treble", "TREBLE", "Treble: the top of the tone stack."},
        {"bass", "BASS", "Bass: the bottom of the tone stack."},
        {"shade", "SHADE", "Shade: dims the 2 to 5 kHz glare, but only when you pick hard. Light playing keeps its shine. Up = more shade."},
        {"clip", "CLIP", "Clip: a switch of 12 positions. It trades the JFETs' soft squash for the harder edge of LED clipping, at about the same amount of distortion."},
        {"sag", "SAG", "Sag: the amp gives under loud playing, like a tired supply: more squash, more sponge, longer notes. It does little until the Master is up around 7 or 8."},
        {"reverb", "REVERB", "Reverb: a spring tank, driven and picked up by the amp's own stages. 0 = dry."},
        {"master", "MASTER", "Master: how hard the power section and the speaker are pushed. It's also the loudness."},
    };
    for (const auto& d : defs) {
        Knob k; k.id = d.id; k.label = d.label; k.help = d.help;
        k.s = std::make_unique<juce::Slider>(juce::Slider::RotaryHorizontalVerticalDrag, juce::Slider::NoTextBox);
        k.s->setLookAndFeel(&look); k.s->setRotaryParameters(juce::MathConstants<float>::pi * 1.25f, juce::MathConstants<float>::pi * 2.75f, true);
        k.s->setPopupDisplayEnabled(true, true, this); k.s->setTitle(d.label); k.s->addMouseListener(this, false); addAndMakeVisible(*k.s);
        k.a = std::make_unique<juce::AudioProcessorValueTreeState::SliderAttachment>(apvts, d.id, *k.s);
        if (auto* prm = apvts.getParameter(d.id)) k.s->setDoubleClickReturnValue(true, prm->convertFrom0to1(prm->getDefaultValue()));
        k.id == "clip" ? k.s->setRange(0, rickhouse::values::kClipTop, 1.0) : k.s->setRange(0, 10, 0.1);
        knobs.push_back(std::move(k)); apvts.addParameterListener(d.id, this);
    }
    out.index = [this] { return apvts.getRawParameterValue("output")->load() < 0.5f ? 0 : 1; };
    out.onPick = [this](int i) { if (auto* prm = apvts.getParameter("output")) { prm->beginChangeGesture(); prm->setValueNotifyingHost(prm->convertTo0to1((float)i)); prm->endChangeGesture(); } };
    out.setTitle("Output"); out.setMouseCursor(juce::MouseCursor::PointingHandCursor); out.addMouseListener(this, false); addAndMakeVisible(out); apvts.addParameterListener("output", this);
    buildWood(); setSize(W, H); startTimerHz(30);
}
Panel::~Panel() {
    apvts.removeParameterListener("output", this);
    for (auto& k : knobs) { apvts.removeParameterListener(k.id, this); k.s->setLookAndFeel(nullptr); }
}
void Panel::resized() {
    const float step = (float)(W - 92) / (float)knobs.size();
    for (size_t i = 0; i < knobs.size(); ++i) knobs[i].s->setBounds((int)(46 + step * ((float)i + 0.5f)) - 46, kKnobY - 46, 92, 92);
    out.setBounds(W - 46 - 128, 62, 128, 28);
}
void Panel::timerCallback() {
    if (still) return;
    const double to = juce::jlimit(0.0, 1.0, (double)(level ? level->load() : 0.f) * 9.0), was = glow; glow += (to > glow ? 0.4 : 0.08) * (to - glow);
    if (std::abs(glow - was) > 1e-3) repaint(400, 40, 100, 70);
}
// four staves of charred oak, always the same ones
void Panel::buildWood() {
    wood = juce::Image(juce::Image::RGB, W * 2, H * 2, true); juce::Graphics g(wood); g.addTransform(juce::AffineTransform::scale(2)); juce::Random r(1897); const int staves = 4; const float sh = (float)H / staves;
    for (int k = 0; k < staves; ++k) {
        const float y0 = sh * (float)k; const auto base = kOak.interpolatedWith(kChar, 0.25f + 0.35f * r.nextFloat());
        juce::ColourGradient c(base.brighter(0.12f), 0, y0, base.darker(0.5f), 0, y0 + sh, false); g.setGradientFill(c); g.fillRect(0.f, y0, (float)W, sh);
        for (int i = 0; i < 90; ++i) {   // the grain
            juce::Path p; float y = y0 + r.nextFloat() * sh; const float drift = (r.nextFloat() - 0.5f) * 6; p.startNewSubPath(0, y);
            for (int x = 0; x <= W; x += 60) p.lineTo((float)x, y + drift * std::sin((float)x / (float)W * 3 + (float)i) + r.nextFloat() * 0.8f);
            g.saveState(); g.reduceClipRegion(0, (int)y0, W, (int)sh); g.setColour((r.nextBool() ? kChar : kOakHi).withAlpha(0.05f + 0.16f * r.nextFloat())); g.strokePath(p, juce::PathStrokeType(0.5f + r.nextFloat())); g.restoreState();
        }
        g.setColour(juce::Colours::black.withAlpha(0.65f)); g.fillRect(0.f, y0 + sh - 1.4f, (float)W, 1.4f);
    }
    juce::ColourGradient v(juce::Colours::transparentBlack, W / 2.f, H / 2.f, juce::Colours::black.withAlpha(0.6f), 0, 0, true); g.setGradientFill(v); g.fillAll();
}
void Panel::paint(juce::Graphics& g) {
    g.drawImage(wood, getLocalBounds().toFloat());
    // the name, stamped into the wood
    g.setFont(serif(58, juce::Font::bold)); g.setColour(juce::Colours::black.withAlpha(0.6f)); g.drawText("Rickhouse", 47, 32, 400, 70, juce::Justification::centredLeft); g.setColour(kCream); g.drawText("Rickhouse", 46, 30, 400, 70, juce::Justification::centredLeft);
    // the lamp
    const float lx = 450, ly = 76, a = (float)(0.25 + 0.75 * glow); juce::ColourGradient halo(kAmber.withAlpha(0.55f * a), lx, ly, kAmber.withAlpha(0.f), lx + 34, ly, true); g.setGradientFill(halo); g.fillEllipse(lx - 34, ly - 34, 68, 68);
    g.setColour(kBrassLo); g.fillEllipse(lx - 9, ly - 9, 18, 18); g.setColour(kChar.interpolatedWith(kAmberHi, a)); g.fillEllipse(lx - 6.5f, ly - 6.5f, 13, 13);
    g.setFont(sans(11, true)); g.setColour(kDust); spaced(g, "OUTPUT", juce::Rectangle<float>((float)W - 46 - 128, 42, 128, 14), juce::Justification::horizontallyCentred, 2.2f);
    g.setColour(kBrass.withAlpha(0.45f)); g.fillRect(46, 128, W - 92, 1);
    for (const auto& k : knobs) {
        const auto b = k.s->getBounds().toFloat(); g.setFont(sans(12, true)); g.setColour(kCream); spaced(g, k.label, juce::Rectangle<float>(b.getX() - 14, b.getBottom() + 4, b.getWidth() + 28, 16), juce::Justification::horizontallyCentred, 1.8f);
        g.setFont(serif(13, juce::Font::italic)); g.setColour(kAmber); g.drawText(juce::String(k.s->getValue(), k.id == "clip" ? 0 : 1), juce::Rectangle<float>(b.getX(), b.getBottom() + 20, b.getWidth(), 16), juce::Justification::centred);
    }
    g.setColour(kChar.withAlpha(0.72f)); g.fillRect(0, kHelpTop, W, H - kHelpTop); g.setColour(kBrass.withAlpha(0.45f)); g.fillRect(0, kHelpTop, W, 1);
    g.setFont(serif(15, juce::Font::italic)); g.setColour(kCream.withAlpha(0.95f)); g.drawFittedText(help, 46, kHelpTop + 12, W - 92, H - kHelpTop - 24, juce::Justification::centredLeft, 3);
}
void Panel::mouseEnter(const juce::MouseEvent& e) {
    for (const auto& k : knobs) if (e.eventComponent == k.s.get()) help = k.help;
    if (e.eventComponent == &out) help = "Output: Mic is a microphone on the speaker. Line is the speaker's terminals, for a cabinet of your own after the plug-in. Both are about as loud; neither changes the amp.";
    repaint(0, kHelpTop, W, H - kHelpTop);
}
void Panel::mouseExit(const juce::MouseEvent&) { help = kIdle; repaint(0, kHelpTop, W, H - kHelpTop); }
}  // namespace rhui

RickhouseEditor::RickhouseEditor(RickhouseProcessor& p) : AudioProcessorEditor(&p), panel(p.apvts, &p.level) { addAndMakeVisible(panel); setSize(rhui::Panel::W, rhui::Panel::H); }
