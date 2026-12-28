# Engine brief

For whoever writes the real-time engine (plug-in and browser). No engine exists. The reference is the ngspice netlist: `hardware/spice/netlist.py` `build(knobs)`, values in `hardware/spice/design.py`,
device models in `hardware/spice/models.lib`. State of 2026-12-25, netlist hash `3111fa45fd23` (`netlist.src_hash()`); when the hash changes, null again.

## Signal path

Every node below is in the deck of `netlist.build`. Input: volts at the jack, 1.6 V peak per full scale (`tools/di.py`). Output: `po` - `sk`, the speaker's volts, then `tools/cab.py`.

| # | Stage | In -> out | Knob | Nonlinear parts, and what they need |
|---|---|---|---|---|
| 1 | Input load, coupling, follower | `jk` -> `g1` | | None in range. Two diodes clamp the guarded input near the +-15 V rails |
| 2 | Q1, follower | `g1` -> `d1` -> `b1` | | J201 with source resistance; only the hardest picks round |
| 3 | Tone stack, follower | `b1` -> `tw` -> `b2` | Treble, Bass | Linear |
| 4 | Gain, first half; follower | `b2` -> `vw` -> `g2` | Gain | Linear (220 uF and 47 nF couplings) |
| 5 | Q2 | `g2` -> `d2` | | J201 that clips both ways, **with memory**: the load capacitor holds the drain up. The source node (`s2b`) hangs on a follower through 150 ohm since 2026-12-27, with 3.9 uF: 138 ohm at 20 Hz, 131 at 100, 39 at 1 kHz. A static curve was wrong here (DESIGN.md, "Oversampling") |
| 6 | Stagger, tapped amplifier | `d2` -> `cpi` -> `cp` | | Linear: first-order cut near 85 Hz |
| 7 | Gain, second half; follower | `cp` -> `gaw` -> `gao` | Gain | Linear. Same knob as 4, after Q2 |
| 8 | Clip's pad, then the J pair | `gao` -> `gja` -> `d3a` -> `jo2` | Clip | Two J201 on a split tail (`s3`, `t3m`; 100 uF, slow state). Drains saturate, gates can conduct; since 2026-12-25 no capacitor at the gate (`RGJ`, 100 ohm from the pad), so `gja` has no state of its own |
| 9 | Clip's share stage | `jo2` -> `S1o` -> `S1c` -> `cw` | Clip | Red LEDs and a 1N4148 in the feedback, then a second set to ground. The LEDs' capacitance (50 pF each at 0 V) is part of the design |
| 10 | Shade | `cw` -> `so` | Shade | Band-pass (`bp`, 3.16 kHz), J201 as a controlled resistor (`vd`, gate `vg`), summer. Its side chain (`hpx` -> `fwr` -> `env` -> `vc`) listens to `so`: **a loop, not a feed-forward** |
| 11 | Reverb send and return | `so` -> `rdo` -> current `VISND`; `tke` -> `rro` -> `rvw` | Reverb | Tank: `tools/spring.py` turns the coil's current into `tke` (`design.TANK`, now input code E). The send lifts the highs, the recovery the lows. The mixer's input loads the knob. Everything else is linear up to the op-amps' limits |
| 12 | Mixer, Master | `so` + `rvw` -> `mx` -> `mstm` -> `mko` -> `mw` | Master | The mixer gives dry and wet 4.8 dB less than before (2026-12-25); an op-amp with 4.8 dB of gain (`mko`) between the Master's two gangs gives it back. 511 ohm above each gang (`design.MIX["make"]["Rtop"]`, 2026-12-27; the tops are `mtp1`, `mtp2`). Both op-amps clip near 14.8 V |
| 13 | Driver pair | `mw` -> `g4a` -> `d4b` | (Sag) | Two J201 on a split tail (`s4`, `t4m`). **The first thing to clip in the power section.** Sag takes tail current out at `s4` |
| 14 | Infrasonic filter with a treble shelf | `d4b` -> `pin` -> `pho` -> `pinp` | | Linear, 30 Hz second order |
| 15 | LM3886, coil, speaker | `pinp` -> `po`, `sk`, `spj` | | Clips at its rails (`vps`, `vns`) less 1.6 V above and 2.5 V below. Feedback from the speaker's return (`sk`, 0.22 ohm) makes about 4.6 ohm of output resistance, so the speaker's impedance is part of the sound |
| 16 | Sag | `sk` -> `dps` -> `dpw` -> `dpe` -> `s4` | Sag | Full-wave rectifier, 79 ms at every setting, then a scaled current into stage 13. States: one voltage. Also a loop |
| 17 | Supply | `vpr`, `vnr` -> `vps`, `vns` | | 2 x 20 V, 0.25 ohm windings, bridge, 10 mF + 4.7 mF a side. The rails move with the playing, whatever Sag is; they matter where stage 15 clips |

The preamp's rails (+22, +15, -15 V) are ideal in this deck. Stages 5 to 15 run into each other through real impedances: take each filter from the deck, not from a part alone.

**Rate.** Measured on an earlier version of this circuit: stages 1 to 5 are right at 48 kHz; stages 8 to 15 need 4x. Shade's envelope and Sag's smoothed voltage are slow. Check it again on this circuit.

**One JFET card:** `J201MX` in `models.lib`, the family's measured card, a subcircuit (since 2026-12-24; beta 1.304 mA/V^2, Vto -0.596 V, soft cutoff and the real part's knee). The plain `J201` beside it is the vendor's level 1 card and is not used. It is the typical part. The engine doesn't model part spread. The op-amps matter only where they clip.

## Knobs

`design.pots(knobs)` gives the wiper fractions, `design.DEFAULTS` the defaults (Gain 8, Treble 7, Bass 3.3, Shade 5, Clip 0, Sag 3, Master 5.3, Reverb 0).

- **Linear:** Gain and Master, each two 10k sections in a row with loads on the wipers (`GAIN_AFTER`, `GAIN_LF`, `MASTER_LF`); the loads make the law. Reverb 10k x 2 (`REV`, `RR`): one section is a plain divider, the other a resistor to ground ahead of it, behind 499 ohm, that takes the last of the wet away at 0. Shade 2k, 1.5k from wiper to top. Sag 10k (`SAG`).
- **Made to order:** Treble 100k and Bass 25k, eleven points each (`TONE_TAPER`) with a monotone cubic between them (`design.ttap`, the same as scipy's `PchipInterpolator`).
- **Clip is a switch, 12 positions, numbered 0 to 11.** `design.clip_decks()` gives what each position puts in the circuit: decks A (pad), B (share stage), C (drive), D (takes the drive off again) in ohms. Deck E and its capacitors are gone since 2026-12-27.
  `design.clip_gains(n)` gives pad, share, drive and trim in dB. The netlist adds nothing but 1 ohm where a deck is at 0. Elements, in order: `RPDX`, the pair, `RS1AF` (C), `RS1X` and `CS1FX` (B, 47 pF) with the strings `DS1LC*`, `RS1L` and `CS1L` (220 ohm + 3.3 nF between that stage's inputs), `RS1BO` (47 ohm at the drive stage's output, inside its loop),
  the first ceiling `RS1C` / `DS1CU*` `DS1CD*` at `S1c`, `RS1DT` (D) over `RS1DB` `CS1DBC` at `S1dv`, the makeup `XS1M` at `S1mo`, the second ceiling `RS1C2` / `DS1EU*` `DS1ED*` at `S1c2`, the follower `XS1B` into `cw`.
- A knob moves the filters around it, so what is stored in the capacitors has to carry over when it turns.

## What to null against

Python needs numpy and scipy; ngspice 47. From `tools/`:

```python
import tran, slot
nodes = ("g1", "b1", "b2", "g2", "d2", "cp", "gao", "gja", "jo2", "cw", "so", "mx", "g4a", "d4b", "pinp", "po", "sk", "dps", "vps")
with slot.spice_slot(1):
    r = tran.run_segment(volts_at_jack, {"gain": 10, "sag": 5}, probes=nodes, source="jack", supply="xfmr")   # 48 kHz arrays by node
```

Start every signal with 0.4 s of silence and leave it out of the null: the supply is still settling then.

1. **Stage by stage:** feed the engine's stage the netlist's own input node and null its output node. That shows which stage is off.
2. **Linear parts:** `hardware/verify/ac.py` `response(knobs, nodes, source="jack")`, complex numbers.
3. **Whole amp:** `po` - `sk` on real playing. `supply="dc"` is a stiff supply and faster; `"xfmr"` is the amp and the final word.
4. **Behavior:** `verify/sagmap.py` (Sag over Gain and Master), `verify/di_frames.py` (four DIs, Shade), `verify/expand.py` (output against input level), `verify/jubilee.py` (Clip at its hardest).
5. **Reverb:** two passes, as in `tools/render.py`: the first gives the coil's current, `spring.py` the tank's voltage.

Quote each run's stamp (`r["_stamp"]`); `overrides=none` and `clean` make it a reference. Pass limits come from the family's test suite, not from here. The mute, the speaker switch and the fault detectors (`spice/power.py`) don't belong in the engine.

**Do not null against `tools/surrogate.py`.** It predates Gain's second half, Shade's loop and Sag.

## Still open

| What | Could change |
|---|---|
| Rise of output against input over Gain and Clip (limit 1.15 dB per dB): 110 and 220 Hz pass, 1.005 at most; 440 Hz is running | Most likely nothing |
| Sag's sense (reopened 2026-12-25): the speaker's voltage in place of its current | `SAG`: the sense resistors and RDP6 |
| Jack capacitor (47 pF, provisional) | One value in stage 1 |
| Reverb send level, tank, cabinet curve | The send is set on the bench against the real tank; `spring.py` uses published figures for another tank; `cab.py` is provisional |

Read every value from `design.py` when building; type none in by hand. Ruled final: Q2 with its bias, both pairs' tails and Shade. The rest is settled but not yet locked.
