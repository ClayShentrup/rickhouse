# Rickhouse

**Coming soon.** An edge-of-breakup guitar amp voiced for the Telecaster: warm and clean when you play lightly, gritty when you dig in, and a sleek, heavy roar when you open it up. From old-school country, alt-country and blues to the sophisticated end of grunge.

Page: https://clayshentrup.github.io/rickhouse/

## The name

A rickhouse is the warehouse where Kentucky bourbon ages. The name comes from the *rick*, the wooden frame the barrels rest on, stacked several high in buildings three, five or even seven stories tall. Every barrel holds the same spirit, but where it sits changes what comes out: up high the heat speeds the aging, down low it goes slowly. That's the amp's idea too: one circuit, and how hard you play it decides what comes out.

## What it will be

- Solid state: JFET gain stages, LEDs and op-amps in the preamp, a class AB power section. Ordinary parts, no valves, no class D.
- A plug-in first: a simulation of exactly that netlist, checked against SPICE. The hardware comes later.
- One amp, one continuous voice. Planned controls: Gain, Treble, Bass, Shade, Clip, Sag, Master, Reverb, and a Speaker out switch (Line, Cab, Mic, SM57).
- Ideas it borrows from research:
  - a wide edge of breakup across the whole picking range;
  - **Shade**, which dims the 2–5 kHz glare only when you pick hard;
  - an input tuned to a Telecaster bridge pickup;
  - a spring reverb with the drip and chirp of a long tank: a model of three springs, built from delays and all-pass filters and set from
    published figures for spring tanks.

A sibling of [Hanwell](https://clayshentrup.github.io/hanwell/), the [UH-20](https://clayshentrup.github.io/unterholz-uh20/) and [Rindu](https://clayshentrup.github.io/rindu/).

No code yet. This repository holds the page until the design starts.

## License

GNU Affero General Public License v3.0 or later (see `LICENSE`), like its siblings.
