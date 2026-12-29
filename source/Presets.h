// Rickhouse's factory presets, shared by the plug-in, the renderer (rickhouse_cli --presets) and the browser page's check. Every preset names every knob
// of the amp (a missing one would keep whatever the last left); the Output switch is the listener's and no preset moves it.
// Clean, breakup and crunch in the names are measured: the share of distortion in the four demo recordings as played (under 15 % clean, under 32 % edge of breakup, under 56 % crunch).
// SPDX-License-Identifier: AGPL-3.0-or-later
#pragma once
#include <vector>
namespace rickhouse {
struct Preset { const char* name; double gain, treble, bass, shade, clip, sag, reverb, master; };
inline const std::vector<Preset>& presets() {
    static const std::vector<Preset> p = {
        //                      gain   treble bass shade clip sag  reverb  master
        {"Edge of Breakup",      8, 7, 3.3, 5, 0, 3, 0, 5.3},
        {"Clean with Spring",    5, 7, 3.9, 3, 0, 0, 5, 7.2},
        {"Tight Crunch",         9.25, 7.7, 1.9, 4, 4, 0, 0, 4.3},
        {"Compressed Crunch",    9.5, 6.3, 3.9, 7, 9, 5, 2.5, 4.5},
        {"Sagging Crunch",       8.5, 5.6, 7, 2, 0, 10, 0, 5.9},
        {"Dark Clean",           3.75, 1.8, 7, 8, 0, 2, 2, 8.7},
    };
    return p;
}
}  // namespace rickhouse
