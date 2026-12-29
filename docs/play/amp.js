// Rickhouse in the browser: what the shared player (player/) needs to know about this amp. The engine is web/rickhouse_web.cpp; `params` is in its id
// order, with the plug-in's names, defaults and help (source/PluginProcessor.cpp, source/PluginEditor.cpp), and the presets are the plug-in's
// (source/Presets.h). tools/web_parity.mjs checks defaults and presets against the plug-in.
// SPDX-License-Identifier: AGPL-3.0-or-later
const one = v => v.toFixed(1);
const knob = (key, def, help) => ({ key, cli: key, label: key, min: 0, max: 10, step: 0.1, def, fmt: one, help });
const preset = (name, gain, treble, bass, shade, clip, sag, reverb, master) => ({ name, values: { gain, treble, bass, shade, clip, sag, reverb, master } });

export const amp = {
  name: 'Rickhouse',
  wasm: 'rickhouse.wasm',
  tagline: 'EDGE OF BREAKUP',
  footer: 'clean when you play lightly, gritty when you dig in',
  site: '../',
  source: 'https://github.com/ClayShentrup/rickhouse',
  // the plug-in's palette (source/PluginEditor.cpp)
  colours: { black: '#17100b', graphite: '#3a2415', steel: '#5a3a21', ink: '#f1e3c8', brass: '#b98a45', mute: '#b09a7c', glow: '#ffd28a', rule: 'rgba(185,138,69,.45)' },
  fonts: { display: 'Georgia' },
  params: [
    knob('gain', 8, "Gain: how hard the JFET stages are driven. Low, it stays clean however you pick; around 8 it's clean when you play lightly and gritty when you dig in; at the top, it roars."),
    knob('treble', 7, 'Treble: the top of the tone stack.'),
    knob('bass', 3.3, 'Bass: the bottom of the tone stack.'),
    knob('shade', 5, 'Shade: dims the 2 to 5 kHz glare, but only when you pick hard. Light playing keeps its shine. Up = more shade.'),
    { ...knob('clip', 0, "Clip: a switch of 12 positions. It trades the JFETs' soft squash for the harder edge of LED clipping, at about the same amount of distortion."), max: 11, step: 1, fmt: v => String(Math.round(v)) },
    knob('sag', 3, 'Sag: the amp gives under loud playing, like a tired supply: more squash, more sponge, longer notes. It does little until the Master is up around 7 or 8.'),
    knob('reverb', 0, "Reverb: a spring tank, driven and picked up by the amp's own stages. 0 = dry."),
    knob('master', 5.3, "Master: how hard the power section and the speaker are pushed. It's also the loudness."),
    { key: 'output', cli: 'output', label: 'output', kind: 'choice', options: ['mic', 'line'], min: 0, max: 1, step: 1, def: 0, fmt: v => (v < 0.5 ? 'mic' : 'line'),
      help: "Output: Mic is a microphone on the speaker. Line is the speaker's terminals, for a cabinet of your own. Both are about as loud; neither changes the amp." },
    { key: 'involts', cli: 'involts', label: 'input volts', kind: 'input', min: 0.1, max: 4, step: 0.01, def: 1.6 },
  ],
  layout: [[{ title: '', keys: ['gain', 'treble', 'bass', 'shade', 'clip', 'sag', 'reverb', 'master'] }]],
  presets: [
    preset('Edge of Breakup', 8, 7, 3.3, 5, 0, 3, 0, 5.3),
    preset('Clean with Spring', 5, 7, 3.9, 3, 0, 0, 5, 7.2),
    preset('Tight Crunch', 9.25, 7.7, 1.9, 4, 4, 0, 0, 4.3),
    preset('Compressed Crunch', 9.5, 6.3, 3.9, 7, 9, 5, 2.5, 4.5),
    preset('Sagging Crunch', 8.5, 5.6, 7, 2, 0, 10, 0, 5.9),
    preset('Dark Clean', 3.75, 1.8, 7, 8, 0, 2, 2, 8.7),
  ],
  idleHelp: 'Point at anything to read what it does.',
  // live input: the engine reads 0 dBFS as this many volts at the guitar jack, as the plug-in does
  input: {
    volts: 1.6,
    aimDb: -6,
    note: 'Rickhouse reads full scale (0 dBFS) as 1.6 volts from the guitar, as the plug-in does. A passive guitar played hard peaks at roughly 0.5 to 1 volt, about -6 dBFS here, so set the input trim until your hardest playing peaks near -6 on the input meter.',
  },
};
