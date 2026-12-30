# Rickhouse

An edge-of-breakup solid-state guitar amp voiced for the Telecaster: warm and clean when you play lightly, gritty when you dig in, and a sleek, heavy roar when you open it up. Built as a real JFET and class AB circuit, simulated part by part.

**[Play it in your browser](https://clayshentrup.github.io/rickhouse/#play)** · **[Listen to samples](https://clayshentrup.github.io/rickhouse/#samples)** · **[Download for Mac or Windows](https://github.com/ClayShentrup/rickhouse/releases/latest)**: `Rickhouse.pkg` (Mac, Apple Silicon & Intel) or `Rickhouse-Setup.exe` (Windows 64-bit). VST3, AU, CLAP and a standalone app.

## The name

A rickhouse is the warehouse where Kentucky bourbon ages. The name comes from the *rick*, the wooden frame the barrels rest on, stacked several high in buildings three, five or even seven stories tall. Every barrel holds the same spirit, but where it sits changes what comes out: up high the heat speeds the aging, down low it goes slowly. That's the amp's idea too: one circuit, and how hard you play it decides what comes out.

## What it is

- **Solid state**: J201 JFET gain stages, LEDs and op-amps in the preamp, and a class AB power section (J201 long-tailed pair into an LM3886) with an analog spring tank driver/recovery and solid-state speaker protection. Ordinary parts, no valves, no class D.
- **Circuit-exact plug-in**: The plug-in and the browser player simulate the exact netlist in [`hardware/`](hardware/), checked against ngspice (`tools/gen_engine_values.py --check`, `tools/spice_null.py`) and verified sample-for-sample between native and WebAssembly (`tools/web_parity.mjs`).
- **One amp, one continuous voice**:
  - **Gain**: clean when you play lightly, wide edge of breakup around 6–8, crunch and roar above.
  - **Treble & Bass**: passive two-knob tone stack ahead of the clipping stages.
  - **Shade**: a dynamic JFET attenuator that dims the 2–5 kHz glare only when you pick hard, leaving light playing bright and open.
  - **Clip**: a 12-position switch (0–11) that holds the distortion level while moving from soft JFET squash to asymmetric LED clipping.
  - **Sag**: a power supply that droops under loud playing and recovers smoothly as you ease off, never swelling back.
  - **Reverb**: a three-spring tank model built from delay loops and dispersive all-pass chains.
  - **Master**: pushes the class AB power section and sets overall loudness.
  - **Output**: **Mic** (close-miked speaker) or **Line** (speaker terminals with the speaker's electrical load still in circuit, for your own cabinet IRs).
- **Six factory presets**: *Edge of Breakup* (default), *Clean with Spring*, *Tight Crunch*, *Compressed Crunch*, *Sagging Crunch*, and *Dark Clean*.

A sibling of [Hanwell](https://clayshentrup.github.io/hanwell/), the [UH-20](https://clayshentrup.github.io/unterholz-uh20/) and [Rindu](https://clayshentrup.github.io/rindu/), sharing DSP foundations from [Rootstock](https://github.com/ClayShentrup/rootstock).

## Building from source

```bash
cmake -S . -B build -DCMAKE_BUILD_TYPE=Release
cmake --build build --parallel --target Rickhouse_All Rickhouse_CLAP rickhouse_tests rickhouse_cli
ctest --test-dir build --output-on-failure
```

## License

GNU Affero General Public License v3.0 or later (see [`LICENSE`](LICENSE)), like its siblings.
