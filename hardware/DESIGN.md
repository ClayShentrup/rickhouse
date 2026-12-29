# Rickhouse design notes

Decisions that the circuit, its models and a future plugin engine depend on, each with the measurement behind it.

**The Master's default is 5.3 since 2026-12-27.** It was 5; the 511 ohm above its gangs take 1.1 dB off there, and 5.3 gives the sound that 5 had. Figures below at "Master 5" are from before.

**The knobs' defaults changed on 2026-12-25,** from Gain 5 / Master 6 to Gain 8 / Master 5 (the others stay: Treble 6, Bass 4, Shade 5, Clip 0, Sag 3, Reverb 0; since 2026-12-27 Treble's 6 is 7 and Bass's 4 is 3.3, the same places on new tapers), so that the amp opens at the edge of breakup. The circuit is the same. What was measured
at the old defaults says Gain 5 / Master 6 below; checks that name no setting run at the new ones from then on.

## Oversampling: where the model needs 4x (2026-12-10)

Two stages in the signal path switch rail to rail when played hard: the J pair and the driver pair. Their harmonics run far
past 24 kHz. At 48 kHz those harmonics alias, and the clipped waveform loses its ultrasonic content. Both errors land in the
slow content that sets the amp's bias shift under hard playing: how it breathes, blocks and recovers after a note.

The surrogate (`work/clipprop/core.py`, and `tools/surrogate.py`) now runs everything at 4x (192 kHz inside, 48 kHz in and
out, AC responses to 96 kHz). That is its verified reference configuration. A plugin engine should spend 4x only where it is
needed:

| Section | Rate | Evidence (hot corner: Gain / Master / Treble / Bass / Sag 10, against whole-amp SPICE) |
|---|---|---|
| Q1, Q2 (to cp) | 1x | Q2 at 48 kHz: d2 within 0.3 dB of SPICE in every band from 0 to 80 Hz; waveform error -37.7 dB re its rms |
| J pair, share, Shade, cw -> g4a | 4x | SPICE's own gja through the J pair's static curve, error against SPICE's d3b: 0.48 V rms at 1x, 0.067 at 2x, 0.010 at 4x, 0.012 at 8x. At 1x its 20-40 Hz content is 2.1x SPICE's; at 4x it is equal |
| driver pair (g4a -> d4b) | 4x | the LM3886's drive against SPICE's: error -15 dB re its rms at 1x, -25 dB at 4x |
| LM3886 clip and supply | 4x | post-note with Q1 / Q2 at 1x and the J pair and driver at 4x: power stage at 1x -57.7 / -45.3 dB re playing (note / chord); at 4x -57.3 / -44.3; all 4x -57.2 / -44.3; SPICE -57.0 / -43.9 |
| Shade's side chain | 1x | a slow envelope, verified against ngspice at 48 kHz; the 4x model runs it at 48 kHz and interpolates |

So the 4x region runs from the J pair's input (cp) to the LM3886's output: upsample at cp, decimate at po. Q1 and Q2 stay at 1x.

The same work fixed two modeling gaps that oversampling alone would not have:

- **Q2 is a circuit, not a curve** (`tools/q2stage.py`, `q2stage.c`). Its unloaded DC curve bottoms near 0.6 V. In the circuit,
  CST's charge holds the drain up, so Q2 keeps pulling current, and RS2B's bypass cap charges as the mean current rises.
  - Before: d2's floor at 7.4 V (SPICE 1.5 V), and its mean shift -222 mV (SPICE -268).
  - Now: the stage is solved sample by sample from an ngspice I(g2, d2) table, with its real drain load and source bypass.
    Mean shift -273 mV; s2b within 0.1 mV of SPICE.
- **The J pair's curve covers +-15 V.** It used to stop at +-3 V. But cp reaches -10 / +4.2 V at this corner, and the drain
  keeps falling past +3 V because the source follows the gate.

**Result:** g4a's 0-20 Hz content while playing is 4.29 mV against SPICE's 4.27 (it was 2.05). The post-note at Sag 10 hot is
-57.0 / -44.0 dB against SPICE's -57.0 / -43.9.

## Speaker switch at power-off (2026-12-10)

**Old MOSFET, void** (2026-12-24): measured with two IRLB4030; the switch is to have two CSD19536KCS and a soft gate, and its times are measured again then.

The family's speaker switch (two IRLB4030 floated by a VOM1271, spice/speaker_switch.py) stays closed through power-off: in the
whole-amp power cycle (verify/power_cycle.py --switch, at Gain 5 / Master 6 and at Gain / Master / Treble / Bass / Sag 10) its VGS is still
6.98 V 5 s after the mains go, because the LED's feed from C_RES+ decays slowly. That is not a fault: the LM3886's mute hold mutes the
part before its rails collapse, and the speaker reads 0.0 V through power-off in both runs. The switch is there for DC faults
(verify/dc_detect.py, verify/dc_protect.py), not for power-off thumps.

## Solver quirk: cold start at a 0.1 us step cap (2026-12-10)

From a cold start (the real supply, verify/power_cycle.py's harness) with the step cap forced down to 0.1 us, ngspice's timestep
collapses at Q1 (the J201 input stage) about 0.036-0.040 s into power-up, with or without the speaker switch in the netlist. It is
a property of the base netlist's start-up at that cap, not of the switch; the house options (step cap = the render step) and the
tight trapezoidal options step through it.

## Solver for whole-amp transients with the speaker switch (2026-12-10)

Whole-amp transients that contain the speaker switch run on a gear set only: `.options interp reltol=1e-3 abstol=1e-9 vntol=1e-5
chgtol=1e-13 itl4=300 gmin=1e-10 rshunt=1e12 method=gear maxord=2` with a 2 us step cap (the set Hanwell uses). The reason: on the
full-length fault run (power-up from cold, a +rail short at Sag 10 at 6.0 s, out to 6.6 s), every other set stalled.
- At 0.148 s, the instant the VOM1271's sense switch W1 turns on, every set stalled except this one. With W1 and S1 replaced by
  smooth equivalents, that stall goes away, so the cause is their switching discontinuity.
- At about 2.764 s, only trapezoidal sets stalled, at a J201 node, with W1 and S1 smoothed too.
- At 6.098 s, the inductive break as the switch opens, the house gear options stalled.

This gear set runs the whole 6.6 s. The switch model is unchanged (the family's block). A solver or model change counts as a fix
only on a full-length run: short runs of the same netlist have passed by luck.

With the block's abrupt card it is the only set found that steps through. One-knob changes to it all stalled on the +rail fault:
- a 1 us step cap and a 4 us cap stalled at the break (6.0986 s);
- reltol 5e-4 stalled at 0.148 s;
- reltol 5e-4 with abstol 1e-10 at 1 us stalled at 0.148 s on all four faults.

The results are still solver-independent. As a cross-check only (not a change to the block), W1 and S1 were replaced by smooth
conductances: W1 off below about 1 uA of LED current as the abrupt card is, S1 1 ohm below 0.521 V. The +rail Sag 10 fault was run full
length on two other gear sets: reltol 1e-3, vntol 1e-6, chgtol 1e-14 at 1 us; and reltol 5e-4, vntol 2e-6 at 2 us. Against the abrupt
model on Hanwell's set, read on actual time points:
- trip 98.54 / 98.53 ms against 98.55 ms;
- speaker 100 ms after the trip 69.5 mV in all three;
- across the switch 41.0 / 41.0 V against 41.2 V;
- TVS energy 0.93 / 0.93 mJ against 0.92 mJ.

Both the model and the solver differ, and the results agree, so no closed-switch start is needed for the fault cases. (The same smooth
model at abstol 1e-10 stalled at 2.859 s on a J201: a base-netlist sensitivity to that abstol, not the switch.)

## Speaker switch: the inductive break, on the solver's actual time points (2026-12-10)

**Old MOSFET, void** (2026-12-24): every trip time, break voltage, energy and safe-operating-area figure in this section was measured with two IRLB4030. The part changes to
the CSD19536KCS (the IRLB4030's safe operating area does not hold on a slow opening) with the family block's gate parts, and the section is measured again.

A shorted output device at 6.0 s (verify/dc_protect.py's fault cases, Hanwell's gear set, 2 us cap), rerun without `interp` so the
break is read on every time point ngspice took, not on an output grid. dc_protect.py's 16 kHz arrays smoothed the spike (29.4 V
across the switch where the real peak is 41.2 V), and its 64 kHz output grid still reads up to 1 V low (40.2 / 43.7 / 42.9 V for these three). The SMBJ33CA sits across the
switch, drain to drain.

| fault | trip | current at opening | across the switch (drain to drain) | FET VDS (the off one) | amp side (po) | speaker's hot end (pox) | TVS peak current / power | TVS energy, conduction | worst TVS window vs Fig. 1, derated to 70 C | MOSFETs' energy | speaker 100 ms after the trip |
|---|---|---|---|---|---|---|---|---|---|---|---|
| +rail, Sag 10 | 98.6 ms | +1.53 A | 41.2 V | 40.7 V | +9.6 V | -31.6 V | 1.52 A / 63 W | 0.92 mJ, 0.07 ms | 36 W over 21 us: 1.4 % | 0.018 mJ | 70 mV |
| +rail, Sag 0 | 45.1 ms | +3.64 A | 43.7 V | 43.3 V | +23.1 V | -20.7 V | 3.63 A / 159 W | 15.3 mJ, 2.9 ms | 82 W over 97 us: 6.3 % | 0.035 mJ | 166 mV |
| -rail, Sag 0 | 27.1 ms | -3.64 A | 43.7 V | 43.3 V | -23.4 V | +20.3 V | 3.64 A / 159 W | 14.9 mJ, 2.9 ms | 82 W over 97 us: 6.3 % | 0.034 mJ | 163 mV |

The SMBJ33CA (Vishay doc. 88392) is rated 600 W at 10/1000 us, 11.3 A IPPM with VC 53.3 V max. The window test is the block
verifier's: the largest mean power over every window width, against Fig. 1's peak pulse power at that width, derated to 70 C
ambient by Fig. 2. The worst case uses 6.3 % of it. The IRLB4030s never reach breakdown (43.3 V against V(BR)DSS 100 V min,
105 V typ), so none of the break energy goes into avalanche (EAS 305 mJ is not engaged); they take only the switching and Coss
energy, 0.035 mJ at most. The Sag 0 cases are the worst: the stiffer rail puts more current through the speaker before it opens.

The speaker's hot end going to -31.6 V (+rail, Sag 10) is the speaker's own inductive kick, not amp energy reaching it. At the
break the voice coil keeps its 1.5 A flowing and drives pox down until the TVS clamps it, 41 V below the amp side's 9.6 V. While
the TVS conducts, the speaker gives out 0.70 mJ and takes in 0.002 mJ; the amp side's 0.22 mJ goes into the TVS. At Sag 0 the
speaker gives out 6.7 mJ and takes in 0.036 mJ while the amp side puts 8.7 mJ into the TVS. At the break the speaker holds 1.75 mJ in
its voice-coil inductance and 8.5 mJ in its displaced suspension (the motional inductance); 9.9 / 50 mJ at Sag 0. Most of the
suspension's share stays inside the speaker as the cone swings back.

## The break with the output coil in (2026-12-16)

The coil (30 uH || 10 ohm, Jantzen 000-0060) sits between the switch and the speaker jack, so at the break it carries the speaker's
current. dc_protect.py on the tree's circuit (the 1M / 2.2 uF delay, the short detector; 64 kHz output grid, which reads the switch's
peak up to 1 V low, as above):

| fault | trip | current at opening | across the switch | amp side (po) | speaker's hot end (pox) | speaker 100 ms after | solver |
|---|---|---|---|---|---|---|---|
| +rail, Sag 10 | 94.6 ms | 1.54 A | 40.7 V | 27.1 V | 31.0 V | 68 mV | smooth W1 / S1, 2 us |
| -rail, Sag 10 | 52.6 ms | 1.70 A | 40.0 V | 27.2 V | 30.0 V | 71 mV | smooth W1 / S1, 2 us |
| +rail, Sag 0 | 43.8 ms | 3.68 A | 43.1 V | 27.2 V | 19.7 V | 159 mV | smooth W1 / S1, 2 us |
| -rail, Sag 0 | (see below) | | | | | | |

The -rail, Sag 0 case stalled on every solver set at 2 us and up, at 6.02658 s, 26.6 ms after the fault (before the coil it tripped
at 27.1 ms). Read from the stalled runs, the switch had not opened: VGS was 8.50 V, falling from 8.65 V over the last 0.3 ms (the
detector had just tripped and the VOM1271 was starting to turn off; the switch opens below 4.5 V). The speaker's current was -3.65 A.
ngspice named the transformer's nodes (a winding, its center tap): the mains at 216 degrees, the -rail's bridge diodes ending their
conduction with the -rail shorted to the chip's output and no Sag resistance. No inductor current is cut there: the supply model has
none in that loop (ideal windings + 0.25 ohm, D1N4007 with CJO 10 pF and TT 100 ns, 10 mF). The break that follows, on paper:

| what holds the current at the break | path when the switch opens | voltage | energy at 3.65 A | rating (sheet) |
|---|---|---|---|---|
| the coil, 30 uH | its own 10 ohm 5 W, in parallel (a local loop; L / R = 3.0 us) | 3.65 A x 10 ohm = 36.5 V across the coil network, decaying | 1/2 L I^2 = 0.20 mJ, into the 10 ohm | 5 W continuous; 0.20 mJ is about 0.04 ms of it |
| the speaker's motional inductance, 7.22 mH | its own RSES 38.6 ohm and CSES (the speaker model's parallel network) | inside the speaker | stays in the speaker (as in the rows above) | - |
| the speaker's 1 mH voice-coil section | its own 20 ohm in parallel | inside the speaker | stays in the speaker | - |
| the speaker's 0.5 mH voice-coil section | the SMBJ33CA across the switch, the IRLB4030s' Coss, the Zobel (10 ohm + 470 nF at the chip) | the switch held at the TVS's clamp | 1/2 L I^2 = 3.3 mJ; with the amp side's share the TVS took 14.9 mJ in this case before the coil (table above) | SMBJ33CA (Vishay 88392): VBR 36.7-40.6 V at 1 mA, VC 53.3 V max at IPPM 11.3 A, 600 W at 10/1000 us (the case above: 6.3 % of Fig. 1 derated to 70 C) |
| the switch | blocks; never reaches breakdown | at most the TVS's VC, 53.3 V; 43.1 V in the +rail, Sag 0 case at the same current | switching and Coss only (0.035 mJ before the coil) | IRLB4030 (Infineon rev. 2.1): V(BR)DSS 100 V min, Coss 670 pF at 50 V, EAS 305 mJ (not engaged) |

So every path is in the model from the parts' sheets, and the hardware has a defined path for the current at the break: nothing to
add. The stall is the solver's, at the bridge diodes' turn-off, and the case is rerun on finer step caps (the smooth set at 1 us, then
0.5 us). If those stall, a labeled test case with the transformer's winding resistance and leakage inductance from its data shows
whether the ideal supply model hides something physical; the supply model of every other row stays as it is.

## Clip: one string set, two ceilings (2026-12-25)

**What was wrong with the old one.** Its feedback strings and its ceiling clipped at nearly the same level on both halves, and each position was fitted so that the suite's distortion figure stayed where it was at Clip 0. The knob held
the figure and hardly changed the sound. The new one is judged on what the ear is given: how far the sound moves from one position to the next, at rest and after a chord, with the loudness held.

**Clip has twelve positions, 0 to 11, since 2026-12-27.** It had eleven before. Today's 3 is new; 4 to 11 are the old 3 to 10 with the same sound. This section, the next one and "Turning Clip" use today's numbers; everything else in this file dated before that day uses the old ones.

**The stage,** from the pad to the next stage (`design.CLIPS`, `netlist.share_stage`):

1. the pad, deck A, ahead of the J201 pair; the pair (its gate straight on the pad, below); 301k / 100k behind 100 nF;
2. the drive, deck C over 1k, with 470 pF across it;
3. the share stage: 1.00k to ground, deck B across the feedback with one red LED one way and one red LED and two 1N4148 the other, and 47 pF across it;
4. 1k into the first ceiling: two red LEDs and a 1N4148 each way;
5. deck D straight from the first ceiling, over 10.0k on 2.2 uF; the makeup, 1 + 1.21k / 1k = 2.21;
6. 1k into the second ceiling, the strings there were before (two red LEDs and two 1N4148 up, three red LEDs down), and a follower.

Four op-amp halves, as before: the follower that stood between the ceiling and deck D is gone (deck D's top includes the ceiling's 1k, and everything around it is scaled by 1.1), and its half drives the next stage now.

| position | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 | 11 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| pad, dB (deck A; deck B gives it back within 0.02) | 0.19 | 0.26 | 0.75 | 2.35 | 5.04 | 7.79 | 10.52 | 13.25 | 15.98 | 18.70 | 21.41 |
| drive, dB (deck C) | 2.72 | 5.45 | 7.54 | 7.94 | 7.80 | 7.36 | 5.84 | 4.41 | 3.27 | 2.42 | 1.81 |
| trim, dB (drive less deck D's loss) | 0.01 | 0.00 | -0.04 | -0.17 | -0.24 | -0.29 | -0.34 | -0.39 | -0.44 | -0.48 | -0.53 |

- **Each deck is one chain of eleven resistors,** tapped, not eleven separate ones: between two positions the switch then joins two taps of the same chain, and every deck stands at the smaller of its two values.
- **No step of a deck is over 2.75 dB,** because a deck that moves late leaves the others' step uncovered ("Turning Clip"). In quiet playing nothing squashes a step, so it reaches the speaker whole, and two decks can part in the same moment: the
  largest move of any turn is 2.75 dB, and 2.76 dB with every resistor at its worse end (2.80 dB if they were 1 % parts). The steps were 2.97 dB between 4 and 5 at first (1.012 of the limit with deck B late and the resistors at their ends), then 2.85.
- **Position 3 is there for the turn, not for the sound.** Without it the step from 2 to 4 moved pad, drive and divider all at once, and with them the mean of the lopsided hard chord at Clip's output, by 1.1 V. The mixer's coupling capacitor (4.7 uF, 47 ms) can't follow that in a turn, and what it still held read
  1.78 of the limit in the engine with deck A late, 0.95 allowed. With 3 between them the mean moves in two parts, 0.64 and 0.47 V. Eleven positions with the new one in place of the old 1 and 2 were tried and don't do: their steps on quiet playing read 1.21. Between 0 and 2, and still at 3, Clip hardly changes the sound (likeness to Clip 0 0.9992 at 3, 0.9965 at 4; 1 is the same sound); the change grows from there, most from 5 to 6.
- **From 3 to 4 the pad's step is 1.6 dB and from 2 to 3 0.5,** and 4 has 0.5 dB less pad than equal steps would give it. On one passage of a hard recording at Gain and Master 10 more pad at 4 differed from 2 by 1.004 of the limit even with every deck on time. The equal steps above it then tie 5 to 4, 6 to 5 and so on; the drive from 6 up is
  higher by up to 0.4 dB to keep the amount of distortion the same.
- **The 44 resistors of decks A to D and the five they work against are 0.1 %, 25 ppm/C** (R0, R0s, Rg, Rd and the first ceiling's 1k; 0805 thin film, Yageo RT0805BRD07...L or Vishay TNPW0805 e3, whose sheets offer every value). What holds the amount of
  distortion from one position to the next is the ratio of the ladders alone, and nothing behind them can trim it. How well it holds (2026-12-27, in the engine): the change of the distortion measure against Clip 0, mean over the recordings,
  in dB; limits 0.20 as drawn and 0.25 with real parts, for one recording alone 0.80 and 0.90.

| Clip | Gain 8, Master 5.3: as drawn | 0.1 % parts | all at their worst ends | largest recording | 1 % parts | Gain 9, Master 4.3: as drawn | 0.1 % parts | all at their worst ends | largest recording | 1 % parts |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | -0.12 | 0.13 | 0.13 | -0.17 | 0.14 | -0.12 | 0.12 | 0.12 | -0.18 | 0.13 |
| 2 | -0.17 | 0.17 | 0.17 | -0.24 | 0.20 | -0.17 | 0.17 | 0.17 | -0.25 | 0.17 |
| 3 | -0.14 | 0.15 | 0.15 | -0.34 | 0.21 | +0.01 | 0.01 | 0.01 | -0.07 | 0.07 |
| 4 | -0.13 | 0.14 | 0.15 | -0.47 | 0.24 | +0.18 | 0.19 | 0.19 | +0.20 | 0.26 |
| 5 | -0.17 | 0.18 | 0.20 | -0.56 | 0.32 | +0.18 | 0.19 | 0.20 | +0.24 | 0.28 |
| 6 | +0.15 | 0.17 | 0.18 | +0.35 | 0.32 | +0.16 | 0.17 | 0.18 | +0.41 | 0.29 |
| 7 | +0.17 | 0.18 | 0.20 | +0.42 | 0.34 | -0.10 | 0.11 | 0.12 | -0.63 | 0.24 |
| 8 | +0.19 | 0.21 | 0.22 | +0.50 | 0.38 | -0.10 | 0.11 | 0.12 | -0.71 | 0.25 |
| 9 | +0.16 | 0.18 | 0.20 | +0.41 | 0.36 | -0.04 | 0.05 | 0.06 | -0.62 | 0.19 |
| 10 | +0.12 | 0.14 | 0.16 | +0.33 | 0.33 | +0.01 | 0.03 | 0.04 | -0.51 | 0.17 |
| 11 | +0.09 | 0.11 | 0.12 | +0.30 | 0.30 | +0.05 | 0.07 | 0.08 | -0.42 | 0.21 |

  All 22 pass with 0.1 % parts; the closest is Clip 8 at Gain 8 (+0.190 as drawn, 0.208 with real parts). **With 1 % parts it fails** at Clip 5, 6, 7, 8, 9, 10 and 11 there (0.377 at Clip 8) and at 4, 5 and 6 at Gain 9: the 0.1 % parts are needed, not a luxury. The table was read just before deck E went and the share stage's network came in. The two closest positions, 5 and 8, were read again after it at both settings and pass: 0.189 as drawn and 0.208 with real parts at the closest.
  **It is made for Masters near the default.** At Gain 8 and a whole step below it (Master 4.3) the upper positions add a little distortion, up to +0.31 at Clip 8; a step above (6.3) the middle ones take a little away, -0.21 at Clip 5. These two are for information: no limit stands on them.

  The 0.1 % columns are scaled from a study with each deck 2 % off. At 25 C; heat adds less than 0.1 % more, and moves all of them much alike. The 1 % parts fail. The five fixed resistors make about half of the effect, the ladder's part nearest to the position most of the rest. The contacts
  (Grayhill: 50 milliohm at the end of their life) add at most 0.001 dB to any step, also at the 8.45 ohm: every deck works against 1k or more. In use the resistors stay far under their ratings (`ladder_watts.py`, 13 V peak held at every position, more than the amp gives: at most 27 mW of 125, in R0 at Clip 0).
- **One design check is missed by 0.002, and accepted:** the suite's likeness between the sound at Clip 0 and at Clip 6 (1 is the same sound) reads 0.9868 at Gain 8, Master 5, where the check asks for 0.985 or less. It makes sure that the first half of the
  knob changes enough. The steps of 2.75 dB cap the pad at 6, and the distortion held even leaves no room for more drive; with eleven positions about 0.9855 was the best inside the other limits (the twelfth leaves 6 as it was), and the even trim that a late deck needs ("Turning Clip") costs 0.0005 more. It is not a threshold of hearing, and every limit that stands for
  something a player can hear is kept. The check stays at 0.985, and its row keeps showing the miss.
- **Clip 0 is the amp as it was:** +0.02 dB, flat within 0.003 dB from 41 Hz up and -0.02 dB at 20 Hz.
- **The 47 pF and the 470 pF** (`clip_wiring.py`) are soldered in. Until 2026-12-27 it was 8.2 pF, and a seventh deck (E) added 6.8 to 390 pF at positions 1 to 10. With the network between the share stage's inputs the loop holds without it, the treble is the same, and a deck, ten capacitors and their faults are gone.
  The check: with 150 pF of wiring on any of the switch's nodes and 15 pF on the two that stay on the board (the drive's + input and the makeup's - input: keep both short), 10 pF from every joint of the ladders to ground (their board at the switch) and the wires to the decks on top (10 cm at most to a lug and 15 to the main board, 1 pF per cm; 5 pF for a lug of the switch with its wafer and 2 pF for a wire's pad, because the switch's sheet gives no capacitance: all our assumptions). B and C have two decks and so two wires to a joint. In all a joint has 27 pF to ground in A and D and 44 in B and C, the far end of a ladder 82 and 116 (until 2026-12-27 a flat 150 at the far ends and 10 at the joints), the op-amps at 5.6 and
  9.6 MHz and the capacitors at both ends, no position rises above the band and 20 kHz stays within 0.27 dB (limit 0.3). That holds for the stated build. With the wires half as long again and 25 pF of board behind the pair's divider instead of 15, both at once, 10 kHz loses at most 0.13 dB (limit 0.2) and 20 kHz 0.50.

**A lost contact on Clip must not make the amp louder.** The rule: with any one contact or wire at the switch open the amp is within 0.8 dB of what it was, or quieter, at every position. A string of resistors in a feedback path is at its loudest when its contact opens, so a wire alone doesn't do it for the drive and the share stage:

  | what opens | what is left | on quiet playing (calculated) |
  |---|---|---|
  | deck A | the whole ladder, Clip 11's pad | up to 21.4 dB quieter |
  | deck D | the whole ladder, Clip 4's divider | up to 8.1 dB quieter |
  | one of the two contacts of B or C | the other one | nothing changes |
  | both contacts of B | the whole ladder | up to 21.4 dB louder, at 0 |
  | both contacts of C | the whole ladder | up to 7.9 dB louder, at 0 |
  | one lead to the main board | the other one | nothing changes |
  | both leads at one end of B | no feedback but the strings and 47 pF | up to 18.3 dB louder, at 0 |
  | both leads at one end of C | no feedback but 470 pF | up to 21.2 dB louder, at 11 |

  That is why B and C run on two decks each, and why each deck has its own wires from the ladders' board. Until 2026-12-27 the second deck was to be jumpered to the first; then one broken wire to the lug in use took both contacts away. The leads to the main board leave from the ladder's two ends, twice each: every common goes to the far end, so an op-amp's feedback stays closed also if both contacts of a pair were lost. Loud playing is held by the ceilings in every case. `clip_lost.py wires` calculates the wiring as a network: 1,200 contacts and wires, each opened alone at every position, none that makes the amp louder; single leads and the jumpers both fail in it. `clip_lost.py` reads every deck open at every position in the circuit: the level at 0.1, 1, 3 and 10 V, and what happens when the contact goes and comes back while a chord rings. Nothing louder than +0.04 dB. The DC at Clip's output ends within 0.28 mV of the state's own, read after 6 s: three time constants of the slowest capacitor there, the pad's 50 uF behind deck A's whole ladder (limit 2 mV; one second after the opening it can still be 3.7 mV, a tail that dies away). When a contact goes or comes back, Clip's charges add at most 0.42 of a plain 3 dB step's click to what an ideal switch of the same jump gives (limit 0.95, as for a turn). With deck D open from 8 to 11 the state's own mean is larger than any normal position's (0.83 V against 0.52): its divider takes away sound but no DC, and the quieter sound no longer reaches the second ceiling. The capacitors behind Clip take it away; the bump reads 0.89 at most, with the jump in it (limit 0.95)


- **47 ohm at the drive stage's output, and 220 ohm with 3.3 nF between the share stage's inputs** (2026-12-27) keep the two op-amps' loops at 45 degrees and more with the switch's wires on them.
  - The share stage: a string that just begins to conduct is a few hundred ohms in the feedback, and all of deck B's wiring, 116 pF by our count, hangs behind it on the - input. Without the network the loop had 42.1 degrees left at the stated lengths and 38.8 with the wires half as long again (Clip 10, the input held at 1.5 V). The network takes loop gain away above about 1 MHz, so the loop closes before the wiring turns it. In the audio band there is only the op-amp's own error between the inputs: no treble is lost. Below its corner the network turns the phase itself, and where a string hardly conducts (0.1 to 0.3 V at Clip 10 and 11) the loop closes just there, at 0.1 to 0.3 MHz: with 2.2 nF and the old 8.2 pF across the feedback 40 degrees were left. 47 pF across the feedback instead of 8.2 cures that (62 at the least there with an op-amp 30 % slow and the longer wires, the parts at their ends); with the feedback's 10.8k at most it lies far above the audio band.
  - The drive stage: at Clip 0 the switch ties its output straight to its - input, so deck C's wiring hangs on the output, and the network on top. With an op-amp 30 % faster than typical that left 43.6 degrees. The 47 ohm lies inside the loop and lets the output go its own way far above the audio band; the 470 pF starts at the output pin. Driven with the hard chord the output has to go up to 0.14 V further for it (7.57 V at Clip 4, of about 13.8 it can give); Clip's output stays the same to -72 dB on the chord and -55 dB on 10 kHz at the chord's peak (Clip 3 and 4, the hardest).
  - With both margins at once, wires half as long again and 30 % more bandwidth: the drive stage 46.8 degrees (Clip 0, input held at +1.5 V), the share stage 46.8 (Clip 5, held at +8.5 V, far beyond playing; 47.5 at Clip 10), read at every position with the input held at 18 voltages from 0.06 to 9 V, both ways, and closer around the lowest; with the parts at the ends of their tolerance 46.3 at the least. Tried and dropped: more capacitance across the feedback alone (22 pF: 39.7), and 1k ahead of the share stage's - input with 68 pF from the output to it, which holds the loop (50.7) but costs 0.45 dB at 20 kHz at Clip 11, 0.3 allowed.
- **The LED's card** (TLHR5400, `models.lib`): the old one was fitted from 1 to 50 mA and stood too low under 1 mA, where these strings work. The new one follows the sheet's Fig. 5 from 0.12 to 8 mA.
- **The smaller capacitors,** 22 uF under both 1k legs (100 before), 2.2 uF under deck D (10), 100 nF after the pair (220), let the stage's DC settle sooner after a loud chord.

## The Clip pair's gate (2026-12-25)

**What was wrong.** The pair's gate stood behind 1 uF and 1M. Over some 6 V at the pad's input the gate conducts, the capacitor charges through it, and the pair stays shut until the charge has gone through the 1M. After half a second of a
110 Hz tone a soft note (0.02 V at the pad) was, at Clip 2:

| tone at the pad's input, peak | 20 ms after it | 200 ms | 500 ms | 1 s |
|---|---|---|---|---|
| up to 5 V | 0.0 dB | 0.0 | 0.0 | 0.0 |
| 7 V | -27 dB | -11 | -4 | -1.2 |
| 10 V | -35 dB | -67 | gone | gone |

The hardest playing, 6 dB up at Gain, Treble and Bass 10, puts -14.2 to +7.6 V there (-14.9 to +8.0 V with every resistor and the rails at the ends of their tolerance). It was not new: the capacitor and the 1M are as old as the pair, and no check played a soft note after a level that high at that node.

**Now the gate hangs straight on the pad through 100 ohm** (RGJ). What feeds it is an op-amp follower whose input is blocked by the 220 uF ahead of the Gain pot, so it stands within a few millivolts of ground, and the pair's own output is blocked by the
100 nF behind it. Nothing is left at the gate that could charge. The pad passes no DC in any position (a capacitor under its leg), so the gate's level doesn't depend on Clip.

- After the highest voltage the amp gives this node: the soft note is within 0.02 dB from 50 ms on at Clip 0, 1, 2, 4, 6, 9 and 11. 13.5 V both ways, which the amp can't give, leaves it 0.4 dB down from 200 ms on at Clip 11 (information).
- Not overloaded, the stage sounds as before: within 0.03 dB from 20 Hz up and with a chord of 0.3 to 5 V at Clip 0, 2, 6 and 11. The sheet's largest offset at the gate changes it by 0.001 dB. At 70 C leakage moves the gate by 0.1 mV; through the 1M it was 2.3 mV.

`clip_turn.py settle` is the check: a soft note after a burst at the highest voltage the amp itself gives that node, lopsided as the amp's own, every position. Burst and note less the burst alone, against the note alone: the note's level is within
1 dB from 50 ms after the burst and within 0.5 dB from 200 ms. The first 20 ms, the worst third octave and the burst's own tail are printed as information, and so is a burst of 13.5 V both ways, more than the amp can give. With the old gate
(`--oldgate`) it fails by tens of dB, as it must. It takes the place of a limit in milliseconds on the stage's DC, which had called 154 ms good while the note was gone for a second.

**The other gates and inputs that a capacitor feeds,** in the whole amp with the hardest of the four recordings 6 dB up (1.4 s, 1.7 V peak at the jack), Gain, Treble, Bass and Master 10, Clip 0, a stiff supply:

| node | voltage there | |
|---|---|---|
| Q1's gate and the input guard (100 nF, 2.2M) | +0.9 to +3.9 V | the guard's 10 V |
| the follower after Q1 (1 uF, 1M) | -6.6 to +6.2 V | op-amp input, 15 V rails |
| Q2's follower (47 nF, 1M) | -1.9 to +1.3 V | op-amp input; Q2's gate hangs on its output |
| the power driver's gate (10 nF, 1M) | -4.8 to +5.7 V | a JFET's gate, the only one left behind a capacitor |
| the infrasonic filter (0.47 uF, 22k) | -1.6 to +2.0 V | op-amp input |
| Shade's rectifier (10 nF, 158k) | -1.9 to +2.0 V | op-amp input |

The driver's 10 nF empties in 10 ms: a soft note 20 ms after a burst of 10 V at that node is 0.4 dB down, after 13.5 V 0.6 dB, and 0.0 dB from 50 ms on.

**The op-amps' own loops** (`stageloop.py`: the sheet's input capacitance and 5 pF of board at both inputs, 116 pF more at the two - inputs wired to the switch and every ladder resistor by resistor with its wires, 100 pF at every output; read between the inputs, four ways, the lowest counts; 45 degrees
at least; with the wires half as long again the lowest of all 25 is 50.2 (the drive stage)). Clip's five, the least over all positions, at rest and with the LED strings and ceilings conducting: the follower into the pad 53.0 at rest (it isn't in the conducting run), the drive stage 51.1, the share stage 55.3, the last follower 58.3, the makeup 63.3. With an op-amp 30 % faster than typical and the wires half as long again the lowest is 46.8.

**The follower into the pad drives a lead,** from its output to deck A and through the pad to the pair's gate. Bare, it had 51 degrees with no wire, 42 with 100 pF of it and 30 with 300 pF. Now 100 ohm (RBGO) stands at its output pin, inside the
loop: the feedback comes from behind it through 1k (RBGF), and above some 700 kHz from the pin through 220 pF (CBGF). With 0 to 600 pF of lead: 48 degrees or more. The level is the same at every Clip position, 20 Hz to 10 kHz; hiss rises
by 0.09 dB(A) at Gain 0 and by 0.02 at most from Gain 3 up. A plain 80.6 ohm would have held 45 degrees, but cost 0.21 dB of level.

The other op-amps: "The op-amps' own loops", further down.

## Turning Clip (2026-12-25)

**The rule** (the family's, for every stepped knob), with contacts that join two positions for 20 ms before they part and one deck 5 or 10 ms behind the others. Both times are our assumptions: the maker's sheet calls these contacts shorting, but says neither how long two positions stay joined nor how evenly the decks run. The drive and the share stage run on two decks each, wired in parallel: such a pair joins with the earlier contact and parts with the later, so its lag is the smaller and its overlap the longer:

1. left between two positions: the level within 1 dB of the two, the peak at most 1 dB over the higher;
2. turned under a chord, all decks together or one of them late, each contact's move against a plain 3.0 dB change of level at the speaker, at the same moment of the same sound, down from the louder of the sounds before and after it: the
   **jump** (rms over the chord's whole period of the difference between those two steady sounds) no larger, and nothing **left over** (what the simulated turn has beyond a clean switch between them, the worst 1 ms within 5 ms after the move)
   larger than that change's own worst 1 ms in the same stretch. With the resistors as drawn a turn may read 0.95 of that at any pair; 1.00 is for their ends (0.1 % and 25 ppm/C over 45 C, the contact worn in one position and not in the other);
3. turned with nothing playing, hot, with every leakage and offset in: under 8.67 mV at the speaker, 20 Hz to 20 kHz, or under the amp's own hiss there if that is more (the level it exceeds 0.1 % of the time, at Gain 0);
4. no turn opens the speaker switch or mutes the amp.

**So Clip can tick when it is turned while a chord rings.** The rule doesn't say that it can't be heard; it says that it is no worse than one ordinary 3 dB step. `clip_turn.py chord`, `quiet` and `guard` are the checks, and `control` shows that rule 2's reading can fail:
larger changes of level at the speaker, made behind the last ceiling, must read larger, 2.75 dB must pass and 3.25 dB fail, up and down, from the two positions and from the loudest and quietest sound between them, and a planted click of 1.1 times the limit must be caught. Two readings came
before this one. The 5 ms after a contact, with the steady sounds masked out, put 3.0 dB steps under 2.5 dB ones. A 3.0 dB step of the deck that moves depends on which deck is taken when several move at once: one move from Clip 2 to today's 4 read 1.11,
1.64 or 2.63 for a change of level of 2.6 dB, because the ceilings squash one deck's step more than another's. What is heard is heard at the speaker, so the change of level there is the measure, and it is not to change again.

**A late deck is read two ways, and either can fail the pair.** A switch that makes before it breaks splits a turn: a deck that goes to a smaller resistance does so when the new contact joins, one that goes to a larger when the old one parts. The simulated turn
has 20 ms between the two, but nobody states that time, and a fast hand shortens it. So the pair is also read as if all decks but one went over at one instant, that one before them or after. Contact by contact the ladder before this one passed at 5-6
with deck B late (0.93); read the second way the pad's step and 0.38 dB of trim came together to 3.13 dB, 1.04 of the limit. So the trim's steps count as much as the pad's: from 4 up it goes down by no more than 0.07 dB a position.

**511 ohm above each of the Master's gangs** (RMTOP1 and RMTOP2, 2026-12-27), on the board, ahead of the leads to the pot's top lugs. A harder pick must never be quieter. At Gain and Master 10, the tones and Shade at 10, a pick twice as hard (-12 to -6 dBFS) was: the loudness fell by up to 0.7 phon in
the 20 to 100 ms after it (100 dB SPL at the listener). Clip isn't the cause. The last J201 pair is: driven far past its limits, it gives a square of the same height either way, and the harder pick only moves the sound to where the power amp has less gain into the speaker. The resistors take 3 dB off at 10, so that 10 now drives the pair as about 9.5 did, and less the further down the knob is.
They were chosen over a resistor at the first gang alone and over one at Gain's top, which would have changed the chord that every reading of Clip's switch is made with.

| fall in loudness, phon, 100 dB SPL, 20 to 100 ms | netlist | engine |
|---|---|---|
| Master 10 without them | 0.690 | 0.739 |
| Master 10 with them | 0.510 | 0.550 |
| Master 9 without them | 0.254 | 0.284 |

The whole amp in ngspice, the mains supply included, on a hard pick from a recording; both sides cut and read alike, Clip, Sag and Reverb at 0. At 80 dB SPL it is 0.411 with them and 0.598 without. Behind the pair, without them, the speaker gets 0.35 dB less than the power amp's input would ask for: 0.24 dB is the power amp's own response into the speaker, 0.08 its clipping at the rails, 0.001 the supply. So the supply has nothing to give here.
The Master's own knob rule holds with them (the engine, also with the pot 10 % off and the J201s at their corners). The default moves from 5 to 5.3, which gives the drive that 5 gave. Element values as in the netlist; the resistors carry signal only, behind CMTOP and CMKO.

**What is left over on the hard chord (Gain and Master 10) is read three ways** (2026-12-26), because there a turn meets two different things. One is Clip's own: a capacitor whose signal voltage is another size at the next position is caught at the contact with the old one, and the offset dies away over its
time constant. The other is the playing's: the JFET pair squashes a lopsided chord, so the mean of its drain moves by about 110 mV for every dB of drive, whether Clip or the right hand changes it. CJO has to follow either. No size of CJO cures that, and not even a battery in its place does,
because a later coupling capacitor then has to follow instead.

1. **Clip's own charges:** the turn with the mean of CJO's charge put on its new value at every contact, 1.00 of the plain 3.0 dB change, 0.95 as drawn. Only the mean may be put right, taken over whole periods of the chord: one here, 18.2 ms, eleven in the whole amp, and one period to the next it has to stand within 1 mV.
   What a contact catches of a capacitor's ripple stays in, because playing louder never leaves that behind. And the mean only where it is playing's: the same chord 3.0 dB louder has to move it at least as far as the turn does, over the levels the turn covers there, so up from this chord at the position where the pair hears it quieter and up to it
   where it hears it louder. The table below has both. `clip_turn.py meanrule` is the control: CPD0, whose charge is all ripple, has to keep its error, so a small enough one has to fail at 9-10; a step on CJO that only Clip makes has to fail at 10-11; the turn as it is has to pass.
2. **The turn as it is,** on the four recordings, contacts at some 790 moments of each pair and direction. A moment is over if the turn leaves more than the limit and also more than the same moment leaves when the playing gets 3.0 dB louder there and Clip stands still. At most 1 moment in 50 may be over, in windows of 1, 5, 18
   and 80 ms. One built chord can't judge this: at 9-10 its largest reading hung on whether one peak 0.35 ms wide fell just after the contact.
3. **Gone in time:** the level and every audible third of an octave within 1 dB of the new settled sound from 50 ms after the turn, and within 0.5 dB from 200 ms.

The mean of CJO's charge on the hard chord, in mV (2-3 and 3-4 from the engine, the others from the netlist):

| pair | 0-1 | 1-2 | 2-3 | 3-4 | 4-5 | 5-6 | 6-7 | 7-8 | 8-9 | 9-10 | 10-11 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| the turn moves it by | 19 | 7 | 54 | 191 | 297 | 292 | 294 | 311 | 314 | 306 | 287 |
| playing 3.0 dB louder, up from the chord | 260 | 263 | 284 | 340 | 334 | 320 | 324 | 342 | 346 | 338 | 318 |
| playing 3.0 dB louder, up to the chord | 347 | 349 | 350 | 350 | 332 | 321 | 325 | 343 | 346 | 337 | 314 |

In all of them the first 0.1 ms after a contact counts only what lies outside the span between the old and the new sound: on a clipped wave's edge the amp's own lag (from the pad to the speaker 90 % of an edge after 6 us, its top after 10, at every position of Clip) leaves it between the two.

`clip_turn.py screen` is the first reading, every deck early and late and all together, at eight moments of the chord, and at 32, 0.57 ms apart, for every turn that reads 0.6 of the pair's largest or more; then around the highest contact of either direction, and the next one within 10 % of it, in steps of 83 and 21 us for as long as it rises, and the peak is the reading. Eight alone were too few: at 10-11 the moment read 0.70 and the peak 0.56 ms beside it 0.88 (2026-12-26). It all happens behind the driver pair's own still curve (it gives about 1.05 V each way, however hard it is driven, and limits before the LM3886 does) and 26 V. The chord at the pad is the whole amp's own
(`clip_chord.txt`; the screen stops if the two are more than 3 % apart, and refuses the wave it used until then, which was 52 % off). The quick circuit searches, the whole amp decides: every contact the quick one reads at .87 or more is run by `clip_turn.py whole`, and that reading counts, over or under (over 64 contacts at 9-10 with 5.5 uF under the pad it read up to .05 above the quick one, and the worst 1.405 for 1.404). A contact closes and opens over 2 us, a straight ramp of its conductance; over 0.2 us the worst turn reads the same within 0.0005. Three checks come before any verdict: that wave; an edge
put into the filters behind Clip, which must not come out before it goes in; and one turn placed first and last in a run of six, which has to read the same within 0.02 of the limit. The last found five errors of the tool in one day, and everything read before them was read again: the phase of those filters taken as degrees where
ngspice gives radians, so that they answered an edge before it came (the second check was made for that); a time step of 10.4 us, too coarse for a clipped edge (0.12 of the limit); the bridge that settles the slow capacitors let go at once, which left the ripple of that instant behind (0.1); a last turn cut off 11 ms after its contact; and the limits behind Clip read on the solver's own 5 us grid, though they make 35 V in 10 us out of a rounded edge (0.05: Clip's output now goes onto a grid four times finer first).

**What the first reading gives, every pair and every moment** (2026-12-27; the engine, which moves the turn through the chord's period in steps of 21 us, every deck early, late or none, up and down, the pad's capacitor at half its value, 25 uF). It agreed with the netlist's peaks within 0.005 at 10-11. The limit is 0.95; the whole amp read up to 0.036 more than the engine, and the resistors' ends add
0.007 to 0.010 (root-sum-square), so the engine may read 0.88.

| pair | 0-1 | 1-2 | 2-3 | 3-4 | 4-5 | 5-6 | 6-7 | 7-8 | 8-9 | 9-10 | 10-11 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Master 10 without the 511 ohm above its gangs | under 0.66 | under 0.66 | 0.715 | 0.698 | under 0.66 | under 0.66 | under 0.66 | 0.767 | 0.881 | 0.882 | 0.879 |
| Master 10 as in this circuit (2026-12-27) | 0.568 | 0.552 | 0.673 | 0.360 | 0.309 | 0.267 | 0.459 | 0.629 | 0.662 | 0.640 | 0.648 |

The whole amp in the netlist, at the engine's peak: 0.910 at 10-11 without the 511 ohm (deck B late, up); with it, but before the soft-note capacitors, 0.753 at 9-10 and 0.756 at 10-11, each at the pair's highest then (deck B late, up), and 0.428 at 8-9 with one contact of C late. With today's values four points are still to be read: 2-3 (3 to 2, deck D early), 8-9 (D late), 9-10 and 10-11 (B late). The reading follows the drive behind Clip, so the resistor that was chosen for another reason, the hardest picks at Master 10, gives the turn its room too. With B and C on two
decks each, one contact out of step isn't the same as both: a pair joins with its earlier contact and parts with its later one. Both cases are in the table and held to the same limit; the second is also what is left when one of the two is dead (`clip_turn.py --bothlate`). The first line of the table is from before that, both contacts together.
Gain 10 is the hardest: at Gain 5 the three highest read 0.631, 0.571 and 0.530, at Gain 2 about 0.50, at the default setting 0.28 at most.

**Nothing playing, hot** (rule 3; `clip_turn.py quiet`; 70 C, every offset and leakage at its bound, every capacitor's included, a deck 0, 5 or 10 ms late, both ways, the offsets up and down, 20 cases): passed on the ladder of eleven positions with this capacitor and this op-amp, and is to be read again on the twelve. The closest was today's 10-11 with deck D 10 ms late: 14.7 mV of 21.1.
What it is made of: the J201's gate leakage into the pad 10.3 mV, the 5 mV that stand at the pad's input 3.5, the op-amps' offsets the rest. It comes when the other decks part; deck D is still joined then and takes less away.
The strings' leakage is hardly in it. Until 2026-12-26 the test drove it through them as a fixed current, and that alone gave 11.2 mV; but 0.4 mV stood across the LED, and a dark junction with nothing across it passes nothing. Now it follows the voltage: the sheet's whole current from about 0.1 V, both ways, and the voltage on each is printed.
Light would drive a current with no voltage there: the case is closed, and no lamp in it may shine on the strings.

**The capacitor under the pad's leg is two 100 uF / 50 V low-leakage electrolytics in series, back to back** (CPD0, 50 uF, UKL1H101MPD). Two things pull at its size, and it was chosen from both sides:

- **Too small, and the turn itself moves it.** The hard chord leaves a charge on it that belongs to the old position; after the contact it settles through the pad to the new one, and that is heard as a tick. What counts is the value after
  years, half of it. Of 11 uF that leaves 5.5, and with that Clip 9-10 reads 1.40 of the limit, 0.95 allowed. 23.5 uF was put out by a reading that no longer counts and has not been read again. 50 uF was chosen for its room: the op-amp below is needed at either size, and as the capacitor ages the larger one has twice as much left.
  At half its value, 25 uF: that is the value all the readings above were made with.
- **Too large, and an offset or a leakage has longer to be heard.** At 70 C the turn puts the hot leakage of the pair's gate and the follower's offset through it. With the follower's old op-amp (OPA1642, 3.5 mV of offset at most) the silent turn at Clip 10-11 failed at 23.5 uF and at
  50 uF, 30.7 and 30.4 mV of 21.1. The OPA2140 has 0.22 mV at most, and with it the same turn is 14.7 mV. That is why the follower and the infrasonic stage are an OPA2140.
- **One 47 uF bipolar had failed too,** 24 of 30 silent turns: at 70 C its sheet's bound is 0.2 Mohm. Of the two back to back only one counts, because the other lies the wrong way round: 0.002 CV at 20 C, times 3.5 at 70 C, 1.4 Mohm. Every capacitor of a hot deck goes through one
  list (`clip_turn.py` `cap_leak`), which prints what it leaves out and why.
- **Voltage:** the hardest of the recordings puts under 0.02 V across the pair at Gain and Master 10, a low E held flat out 0.20 V, 41 Hz (under the guitar's range) flat out 0.43 V, all with 40 uF. With one part 20 % high and the other 20 % low, the smaller one's share is 0.01, 0.12 and 0.26 V.
- **Lows:** within 0.004 dB of no capacitor at all at 41 Hz, and 0.001 dB at 82 Hz, at every position (with 11 uF it was 0.05 and 0.01).
- **After hard playing** the pad's own charge lets a soft note through untouched: `clip_turn.py settle`, 0.02 dB at the amp's own highest voltage. **At switch-on** the node stands within 0.01 mV at the speaker after 3.1 s, when the mute opens, and is under the silent limit from 0.40 s.

## Clip's LEDs and their leakage (2026-12-25)

A string in the feedback of the share stage lies across up to 11k, and at Clip 11 a soft chord is a few tens of millivolts there. An LED that leaks takes part of it. The change of level at Clip 11 with every LED leaking alike:

| each LED leaks | chord of 0.03 V | 0.3 V | 3 V |
|---|---|---|---|
| 0.11 uA | -0.11 dB | -0.01 dB | 0.00 dB |
| 1 uA | -0.63 dB | -0.08 dB | -0.01 dB |
| 10 uA (the sheet's figure at 25 C) | -3.4 dB | -0.6 dB | -0.03 dB |
| 226 uA (that figure doubled every 10 C to 70 C) | -4.8 dB | -4.5 dB | -0.8 dB |

The sheet can't rule the lower rows out: it gives 6 V at least at 10 uA, a breakdown figure, and nothing else. So the builder checks each LED (README, "Clip"): 5 V backwards through a 10M meter, in the dark, under 20 mV, which is 2 nA.
Doubled every 10 C that is 0.045 uA at 70 C. Sound LEDs leak far less. Used as a leakage of 0.11 uA, 5 nA would do for the sound; 2 nA costs nothing more to ask for. The turn with nothing playing doesn't need it: next to nothing stands across the strings then.

## Clip strings rebalanced; the drive refit's fit / cert split (2026-12-11)

**Replaced on 2026-12-25** ("Clip: one string set, two ceilings"). Kept as the record of the circuit before.

The share stage's feedback strings move from 4 red LEDs up / 2 down with a one-sided knee (6.05 / 3.03 V at 1 mA, 2.00:1) to
2 red LEDs + a 1N4148 up / 2 red LEDs down with no knee (+3.64 / -3.03 V at 1 mA, 1.20:1; +3.98 / -3.29 V at 5 mA). That is the
family's ruling: every amp's clipper should be in the ballpark of a Silver Jubilee's diode clipper, about 2.90 / 2.27 V at 5 mA
(1.27:1), not lopsided. A two-sided knee (LED + 1N4148 down / LED + 2 x 1N4148 up through 47k) was tried and dropped: the ceilings
alone hold, and the knee pushed step 10's drive below -1 dB with its loudness mean out of the 0.3 LU gate.

The drive law (one A per Clip step, hardware) is refitted on these strings. The fit set is the 12-context corner (Gain 8-10 x
Master 1-5.5, tones at their defaults: the region that set the law before) plus the first 24 contexts of the screen's Latin
hypercube (seed 20261207), with A on a -1..+4 dB grid (the corner's tables run -2..+5; the fit uses the grid both cover). If a
step's optimum lands on that grid's edge, the grid is extended for that step before fitting. The fit is then certified on the
full context count by certS --lhs on a fresh seed (20261210 or later), not on the fit set. If any context fails there, the fit set
is widened and the law refitted; no point is excused.

The fit: steps 1-3 came out feasible at +3.75 .. +4.00 dB, on the -1..+4 grid's top edge, so their grid was extended to +5 on the
24 contexts; their intervals stayed inside it (+3.75 .. +4.00, +3.75 .. +4.25, +3.75 .. +4.00). Feasible A per step on all 36
contexts (hold t <= 1, loudness_dis mean within 0.3 LU and each within 1 LU; linear in A between the 1 dB grid points):

| Step | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 |
|---|---|---|---|---|---|---|---|---|---|---|
| Feasible A (dB) | 3.75 .. 4.00 | 3.75 .. 4.25 | 3.75 .. 4.00 | 3.00 .. 3.25 | 2.75 .. 3.00 | 1.75 .. 2.25 | 1.00 .. 1.25 | 0.75 .. 1.25 | 0 .. 0.25 | -0.25 .. 0.25 |
| A then | 3.875 | 4.0 | 3.875 | 3.125 | 2.875 | 2.0 | 1.125 | 1.0 | 0.125 | 0 |
| **design.py A now** (refit on the share stage at a tenth of the impedance, 2026-12-15) | 3.625 | 4.0 | 3.875 | 3.5 | 3.125 | 2.625 | 2.125 | 1.625 | 1.25 | 1.0 |

Each step took the middle of its interval in that fit (the feasible rows are that fit's; the drives built are the last row). The intervals are a quarter dB wide, so the cert on the fresh seed is what decides it.
Audibility (the suite's two halves, weighted by each context's clean weight) is judged by the cert, not by the fit's raw R.

## The strings' junction capacitance and the Clip stage's impedance (2026-12-12)

The values of R0 and R0s below still stand; the strings, the drives and the depth of 30 dB are the ones before 2026-12-25.

The SPICE compare at Clip 10 (tag rt) failed at a clean context (ctx 11, Gain 3.4): SPICE +3.70 dB of apparent distortion
against Clip 0, the surrogate -0.06, tolerance 0.10. Ctx 24 failed too (+1.85 vs +0.07), and Clip 6 failed at ctx 11.

- **Cause.** The share stage's string LEDs have about 50 pF each at 0 V (Vishay doc 83012 rev. 2.7, the TLHR5400's only Cj
  figure, typ). That is about 26 pF across the strings, in parallel with the 306k feedback at Clip 10: a pole near 20 kHz. At cw it
  measured -0.27 / -0.52 / -1.12 / -2.68 dB at 1 / 4 / 8 / 15 kHz against Clip 0. With the strings' CJO and TT at 0, Clip 10 was
  flat within 0.16 dB.
- **Probes.** All at ctx 11, Clip 10, with only the string LEDs changed:
  - TT 0: +3.70 dB, so it is not the diffusion charge.
  - CJO 2.97 pF: -0.01 dB.
  - VJ 1.7 / M 0.5: +3.68 dB, so it is not the C-V shape.
  - The linear transfer alone, applied with its phase, reproduces it: +3.28 dB at ctx 11 Clip 10, and +0.28 at Clip 6, equal to
    SPICE's. It is linear: the pole's phase lag, read against Clip 0's linear reference.
- **What it does to the sound.** After the cab on the 4 DIs at Clip 10: 5-10 kHz -0.6 dB and the centroid down 2-3 %. Clip 6 is
  about -0.1 dB.
- **The fix: the share stage at a tenth of the impedance.** R0s = 1.00k with deck B at x R0s / R0 (30.6k at Clip 10), which puts
  the pole above 150 kHz. The pad's R0 goes to 3.32k at the same time, for its noise.
  - SPICE at ctx 11 / Clip 10 with the share stage at x 0.1: -0.13 dB.
  - Rejected: keeping the circuit and modeling the pole (Clip 10 stays darker); series silicon in each string (no extra parts,
    but a harder knee, and ctx 11 still read +0.35 dB); a matched-tau cap ladder across deck A (it cancels against a Cj that
    varies from part to part: makers' 5 mm red LEDs run 11-50 pF at 0 V).
- **The checks** (r0s/r0s_chk.py, SPICE small-signal and noise; the design review's conditions):
  - SNR at the speaker, cab-out, A-weighted (the DIs' spectrum through .ac against .noise): unchanged at Clip 0, and better by
    +0.02 to +0.41 dB at Clip 6 and 10 at ctx 11, ctx 24, lead (Gain 9, Master 4) and high Gain (Gain 10, Master 10).
  - Clip 0's response: identical (0.000 dB, 20 Hz - 20 kHz).
  - Bass: every step is within 0.017 dB of Clip 0 at 41 Hz re 1 kHz. The old circuit lifted 41 Hz by up to +0.18 dB at Clip 10
    against its own Clip 0, from the same strings' capacitance. The J pair's coupling cap alone (gate over pad tap) moved
    -0.0001 dB.
  - Loads: the stagger buffer drives at least 3.32k (3.6 mA at the hottest material's 11.95 V peak). The share stage's op-amp
    drives at least R0s + x' = 1.41k (step 1); its drive input peaks at 6.34 V (Gain 10, Treble and Bass 10, step 1), so 6.3 mA
    through R0s, against the OPA2134's +36 / -30 mA. The compensation search
    (mc_final.py) now peaks at 0.05 dB, and 20 kHz is within -0.02 dB.
  - SNR change at Clip 10 from the share stage alone (x 0.1, pad at 10k): -0.04 dB at ctx 11 and -0.11 dB at ctx 24. Reopening the
    top octave lets back slightly more hiss than signal. The pad at 3.32k more than pays for it.
- **The card.** TLHR5400's TT is now 90 ns. It was 4.32 us, from a generic LED. 90 ns is the speed of response of HP's
  high-efficiency red, the same GaAsP-on-GaP chip: HLMP-0301, HP 5968-4160E, 1999; HLMP-C215, Avago AV02-1561EN, 2014. CJO stays
  at Vishay's 50 pF.
- **The measures.** core.Context.hold and spicechk2.compare now read each setting's pdl against that setting's own linear
  reference, as the suite does (amp.render(x alin, same knobs) / alin). SPICE's comes from its .ac transfer at the setting. A
  linear difference between Clip steps can no longer read as distortion.

## Input: a follower drives Q1's gate (2026-12-14)

**What was wrong.** The 100 nF input coupling capacitor fed Q1's gate directly (through a 10k stopper, 2.2M to the gate reference).
From about +9 dB over a natural hard pick, Q1's gate conducts (Vgs +0.22..+0.50 V, 9-13 uA, 1.4-7.9 nC per pick at +12 dB). That
current charged the 100 nF, and the charge took 0.22 s to leave through the 2.2M. So Q1's bias shifted after every hot pick, and
the clipping stages after it turned the reshaped note into less output the harder the pick (work/inblock: the level ladder lost up
to 2.2 dB at the hot corner).

**The block (UH-20's, adapted).** The jack: 1.5M to ground and a 110 pF C0G. A 100 nF film couples it into the follower's input
node, which has 2.2M to the 2.18 V gate reference. RPI (390R) runs from there to the + input of an OPA1655 follower on the
+/-15 V rails. The follower drives Q1's gate DC-coupled through 100R. There is no capacitor at the gate and no leak of its own, so
a hot pick's gate current comes from the op-amp and charges nothing.

The input is protected by a guarded clamp:
- a BAV199 pair, antiparallel, between the input node and a guard node;
- the guard fed from the follower's output through 1k;
- a BAV99 from the guard to +/-15 V;
- since 2026-12-24, a 1N4148 and a 10 V zener (BZX84C10) in series from the guard to ground, and 100 ohm (RJS) between the jack and the
  100 nF ("With the supply down, and a source left plugged in", below).

While playing, the guard copies the input to within the op-amp's offset, so the BAV199 carries nothing.

Three differences from UH-20's block, each to keep what Rickhouse had:
- **2.2M to the gate reference, not 1M to ground.** Q1 is biased from vref, so its operating point is unchanged, and so is the
  pickup's resistive load (1.5M || 2.2M).
- **The 10k stopper is gone.** It sat in series with the pickup at the gate.
- **The jack's C0G is 110 pF (was 100).** It takes the place of the gate's Miller capacitance that used to sit behind the 10k.

**Response** (ngspice .ac, whole amp, Gain 5 / Master 6 with Sag 0 / Shade 0; work/inblock/inresp.py):

| pickup | old: resonance, height over 200 Hz | follower, 110 pF | speaker vs old, 41 Hz-20 kHz |
|---|---|---|---|
| Tele bridge (design.PICKUP, 250k pots) | 2437 Hz, +1.21 dB | 2437 Hz, +1.22 dB | -0.02 .. +0.06 dB |
| humbucker (8.2k / 4.4 H / 470 pF, 500k pots, .022 uF) | 2465 Hz, +6.78 dB | 2465 Hz, +6.78 dB | -0.02 .. +0.07 dB |

Other C0G values:
- At 100 pF the humbucker's resonance moves +14 Hz.
- At 120 pF both resonances move -14 Hz and the top end drops 0.17 dB.
- The flat +0.04 dB is the 10k's divider loss, now gone.

**The load at the jack** (2026-12-15, the design review's ruling). The target is the instrument input every DI, sample and judgement of
this amp went through: the interface's Hi-Z input, 1 MΩ by UA's hardware manual ("Default Input Impedance 1M Ohms (variable via
Unison plug-ins)"; no capacitance published). A valve input's Miller capacitance would be authentic to the references' hardware, but
nobody has heard this amp that way. So:
- **Rjack 1.82M** (was 1.5M): with RB1 2.2M, 996k at the jack (was 892k).
- **The C0G is provisional at 47 pF**, the minimax over the interface's possible capacitance (0-100 pF). Its only job was the resonance
  (no series resistor ahead of it; RF is RPI, the OPA1655's EMI filter and the low-capacitance clamp). When the interface's capacitance
  is measured, the C0G becomes that figure less the layout's 5 pF, and design.APOLLO's assumed 100 pF (used by the DI inversion) is
  replaced by the same figure.
- Previously (892k with 110 pF): within 0.3 % and 0.03 dB of a valve input, but 1.3 % / +0.40 dB (Tele) and 6.0 % / +0.13 dB
  (humbucker) from a bare 1 MΩ (work/inblock/jackload.py).

Resonance against the interface at 1 MΩ with the capacitance in each column, jack 1.82M (work/inblock/jackload2.py; C0G + 5 pF layout):

| C0G | 0 pF | 25 pF | 50 pF | 100 pF |
|---|---|---|---|---|
| 110 | Tele -0.4 % +0.51 dB; HB -6.3 % +0.30 | -0.7 % +0.39; -4.9 % +0.22 | -0.8 % +0.28; -3.5 % +0.16 | -0.3 % +0.06; -0.8 % +0.03 |
| **47** | +0.4 % +0.23; -3.0 % +0.14 | 0.0 % +0.12; -1.6 % +0.07 | 0.0 % +0.01; -0.1 % 0.00 | +0.5 % -0.21; +2.7 % -0.13 |
| 22 | +0.4 % +0.12; -1.6 % +0.07 | 0.0 % +0.01; -0.1 % 0.00 | -0.1 % -0.11; +1.3 % -0.07 | +0.4 % -0.32; +4.2 % -0.19 |
| 0 | +0.1 % +0.02; -0.3 % +0.01 | -0.3 % -0.09; +1.2 % -0.06 | -0.4 % -0.21; +2.7 % -0.13 | +0.1 % -0.42; +5.5 % -0.26 |

**Rated input: 2.5 V peak at the jack** (UH-20's basis):
- A hot bridge humbucker played hard is about 1.7 V.
- Plus 3.4 dB of margin.

Our hardest picks reach 2.24 V at +12 dB over natural, and 2.5 V at +13. Inside the rating nothing charges. Q1's gate conducts
memorylessly from the follower. The follower swings +/-13.5 V and its input range reaches 12.75 V, so Q1's junction stays the soft
limiter above the rating too.

**RPI: 390R**, by UH-20's rule. It is the smallest standard value that keeps the op-amp's input at or under half its 10 mA
absolute maximum in every steady fault (work/inblock/infault.py). In the 18 V fault the input current is:

| RPI | op-amp input, 18 V fault |
|---|---|
| 330R | 5.50 mA |
| 360R | 5.06 mA |
| 390R | 4.68 mA |
| 430R | 4.26 mA |

330R does not carry over from UH-20: here the clamp node rests at 2.18 V, not 0 V.

**What the jack survives, as first built** (before the 100 ohm and the guard's zener, supply up; ngspice, the input section standalone with the OPA1655 macro's own input steering diodes; RPI 390R):

| fault | BAV199 | BAV99 | over continuous rating (BAV199 160 mA / BAV99 215 mA) | op-amp input | op-amp output | gate back within 10 mV |
|---|---|---|---|---|---|---|
| charged cable, 1 kV on 600 pF via 50 ohm | 19 A | 19 A | 0.15 / 0.14 us | 100 mA, 5.0 nC | 42 mA | 2.3 s |
| IEC 61000-4-2 contact, 8 kV, 150 pF / 330 ohm | 27 A | 26 A | 0.25 / 0.23 us | 127 mA, 9.3 nC | 50 mA | 2.5 s |
| 18 V switched in for 0.3 s (10 ohm) | 233 mA | 232 mA | 0.46 / 0.07 us | 4.68 mA | 1.0 mA | 1.6 s |
| line, +24 dBu (17.4 V peak, 1 kHz, 100 ohm) | 1.7 mA | 0.7 mA | none | 2.39 mA | 1.0 mA | 1.0 s |
| 100 W / 8 ohm speaker (40 V peak, 1 kHz) | 22 mA | 21 mA | none | 3.28 mA | 1.2 mA | 1.6 s |

Every excursion over a continuous rating lasts under 0.5 us, inside the 1 us surge ratings (BAV199: 4 A; BAV99: 2 A). The op-amp's
input sees at most 9.3 nC, inside its 2 kV human-body-model qualification (0.2 uC).

Recovery is the 100 nF's charge leaving through the 2.2M (0.22 s), so it is slower than UH-20's 0.6 s. It follows from keeping
the pickup's load. Loud, not harmful.

**With the supply down, and a source left plugged in** (2026-12-24, verify/infault.py; the bench takes its lines from the registered deck,
the rails held at 15, 10, 5, 2 and 0 V, or dead with 22 uF and 1k on each). Two faults were found and mended:

1. *The input could stay shut.* Past its input range (2.25 V under the +15 V rail) the OPA1655's output stands at the rail; it does not
   reverse (SBOS901C, 7.3.1). The guard followed it there, and the BAV199 then fed the input node from the guard. A source stepping +12 V
   or more held the node at 14 V for as long as it stayed plugged in (13.2-14.9 V over rails of 14.2-15.8 V). The 10 V zener and a 1N4148
   stop the guard under that range. Now +-12 and +-18 V, left in, are back at the 2.18 V rest 2 s later at 0, 27 and 70 C, at both ends of
   the zener's range (9.2-10.96 V), with the rails at 14.2, 15 and 15.8 V. Without the zener every positive step fails. Negative steps need no
   help: the input range reaches the negative rail and the charge leaves through the 2.2M. An 11 V zener passes the same rows with less room.
2. *Too much current into the op-amp's pin.* With 18 V on a live 3 m cable (six sections of 150 nH and 50 pF, 1 ohm at its far end) plugged
   in while the rails are down, the clamp's diodes took amperes and dropped volts, and RPI passed 17.7 mA; the sheet allows 10. The 100 ohm at the
   jack limits the current where it arises: 4.47 mA at most, over RPI 1 % low, 0 and 70 C and the zener's range. RPI alone would have had to be 750 ohm.

| mA into the pin, peak / from 100 us on | rails 15 V | 10 V | 5 V | 2 V | 0 V | dead |
|---|---|---|---|---|---|---|
| +18 V through 10 ohm | 0.00 / 0.00 | 3.51 / 0.30 | 3.98 / 0.45 | 4.15 / 0.48 | 4.26 / 0.79 | 4.26 / 0.76 |
| -18 V through 10 ohm | 0.36 / 0.03 | 3.51 / 0.29 | 3.92 / 0.27 | 4.13 / 0.53 | 4.26 / 0.73 | 4.26 / 0.70 |
| line, 17.4 V peak, 1 kHz | 2.71 / 2.71 | 2.88 / 2.88 | 2.98 / 2.98 | 2.99 / 2.99 | 3.01 / 3.01 | 3.01 / 3.01 |
| speaker line, 40 V peak, 1 kHz | 3.35 / 3.35 | 3.35 / 3.35 | 3.35 / 3.35 | 3.35 / 3.35 | 3.36 / 3.36 | 3.35 / 3.35 |

- Limits: 10 mA at any instant (the sheet's, given without a time); 5 mA from 100 us on (this project's reserve, which is about heating); at the
  corners 9.5 mA. The two discharges: a tenth of what the part is qualified for, 2 kV human-body model (sheet, page 4), so 20 nC and 133 mA.
- **Limits changed after a failure.** The first run used 5 mA at every instant and failed 10 of 36 rows (8.9 mA at most, on the edge). The discharges
  were first compared with an earlier circuit's charge plus a tenth; the 100 ohm broke that (7.98 nC against 6.69 for the charged cable) while it cut the
  same row's peak from 101 to 34 mA. The present limits are what the part can take, not what an older circuit did.
- **Switching on, nothing plugged in** (`infault.py power`): with the zener PASS, 0 of 35; the input rests at 2.18 V and never passes 2.19. The rails are the whole amp's own, recorded by
  `switch_mains.py` at 108, 120 and 132 V from cold and with the mains off for 0.1, 0.5 and 2 s, at 0, 27 and 70 C and both ends of the zener's range. **Without the zener the real rails do no harm either**
  (0 of 30). The input stays at 14.1 V only when all three rails are there at full voltage from the first instant, at 70 C: the state exists, but the amp's own power-up does not lead
  into it. What the zener is needed for is a positive voltage at the jack, where without it 26 of 52 rows stay shut.
- Discharges with the rails down: the cable (1 kV on 600 pF) 7.0-8.0 nC, 35 mA; the body (8 kV, 150 pF, 330 ohm) at most 10.2 nC, 79 mA.
- Playing: at its lowest and 0 C the zener takes 5 uA at a guard voltage of 9.42 V, 7.2 V peak at the jack: 9.2 dB over the 2.5 V rating and 18.7 dB
  over the hottest recorded picking. Up to 18 dB over the recorded level nothing changes (R 0.99999 at Q1's drain). At 24 dB over it, 9.8-13.4 V at the
  jack, the zener does act; the follower's own range ends at 10.6 V.
- **The sound is unchanged** (whole netlist, Gain 5, Shade 0, new against old at the speaker): R 0.999999 on Red Rocks and 1.000000 on the puzzle lead (0.45 s around each one's loudest frame, a time
  step of 2 us at most; limit 0.9999). The old circuit against itself at another step reads 0.999997 and 0.999999. No third octave from 80 Hz to 5 kHz moves by more than 0.0013 dB. At the usual
  10 us step the same comparison read 0.99955 on Red Rocks: that was the solver, above 5 kHz. So the sound measured before these parts stands for the amp with them.
- Hiss at the speaker with both parts against neither: at most +0.01 dB(A), either pickup fixture, at Gain 5 / Master 6 and at Gain 10.
- The 100 ohm sees 3.2 W for about 10 us (18 V into the 100 nF). A Vishay CRCW1206-HP allows more than 100 W for that long (doc. 20043, page 5).

**Hiss at the speaker** (work/inblock/in_noise.py; RPI 390R):
- Method: ngspice .noise with every source in (each resistor, the J201s' flicker cards, every op-amp's en). The follower's own
  noise comes from TI SBOS901C (en 11.8 / 4.3 / 2.9 nV/rtHz at 100 Hz / 1 kHz / 10 kHz, fitted as en^2 = a^2 + b/f; in 6 fA/rtHz).
  It is injected through its exact transfers: a 1 V source in series with the + input and a 1 A source into it, each alone.
- The table is dB(A) against the old input, 20 Hz-20 kHz:

| setting | old, shorted (dBV(A)) | shorted | Tele | humbucker | worst third octave | follower's own share |
|---|---|---|---|---|---|---|
| Gain 5 / Master 6 | -53.56 | -0.05 | -0.05 | -0.05 | +0.00 | -32 dB |
| G1/M10 | -37.87 | -0.00 | -0.00 | -0.00 | +0.00 | -55 dB |
| G10/M1 | -70.80 | -0.53 | -0.38 | -0.43 | +0.00 | -21 to -23 dB |
| G10/M10 T10 B10 | -25.79 | -0.99 | -0.58 | -0.71 | +0.02 (40 Hz) | -19 to -21 dB |

At or below today's everywhere. Removing the 10k stopper makes the input stage up to 1 dB(A) quieter where it matters. The one
band at +0.02 dB is 40 Hz, the OPA1655's 1/f noise.

## Hiss at the speaker, and a note against it (2026-12-23)

[`verify/noise.py`](verify/noise.py), guitar connected and silent, stiff supply, 20 Hz-20 kHz A-weighted. Two corrections since the table above:

- The three regulators' own noise, the op-amps' 1/f and supply rejection, and what reaches the return through the springs are now in it.
- The J201 card's flicker term was too large. At 100 uA it puts 34 nV/rtHz at the gate at 1 kHz and 106 at 100 Hz, where the sheet's curve reads 8 and 12
  (Vishay Siliconix J/SST201, 70233 Rev. G, page 5; the table on page 2 says 6 typical at 1 kHz). The tool now puts the sheet's excess at each gate. The
  signal model is unchanged. With this Gain 5 / Master 6 read -56.5 dBV(A) where the same circuit read -52.7: a correction of the model, not a quieter design. Every hiss figure dated before this, the table above included, carries the old term. They compare circuits with each other;
  they are not the floor.

The note is 220 Hz at -24 dBFS (0.10 V peak at the jack), Master 6 and the other knobs at their defaults:

| Gain | hiss, dBV(A) | the note, dBV(A) | note over hiss | THD |
|---|---|---|---|---|
| 1 | -58.4 | -28.2 | 30.2 dB | not run |
| 2 | -57.9 | -18.2 | 39.7 dB | not run |
| 3 | -57.5 | -11.9 | 45.6 dB | 0.0 % |
| 5 | -56.5 | -4.0 | 52.5 dB | 0.3 % |
| 10 | -43.9 | +12.0 | 55.9 dB | 24.7 % |

Gains 1 and 2 are small-signal figures. Below Gain 3 the floor is what follows the Gain pot (its second section, the buffer, Q2 and its source resistor, in
nearly equal parts), so turning Gain down stops lowering the hiss. The table is the circuit before the Gain pot's second section moved (next section).
The figures are typical: neither the J201's sheet nor the regulators' gives a maximum for noise.

## The Gain knob's second section follows Q2 (2026-12-23)

**The fault.** With both sections of the Gain pot ahead of Q2, Gain 2 took 34 dB off the note before Q2 and none off the noise of Q2 and what drives it. At the
same loudness, with the same J201 noise in both models, a quiet clean note (220 Hz, -24 dBFS) sat closer to the hiss than in the family's Hanwell: 14 dB closer
at Gain 1, 7.8 at Gain 2, 3.7 at Gain 3.

**The change.** Section 1 (1.74k on its wiper) stays ahead of Q2's gate follower. Section 2 sits after the stagger's amplifier: 22 uF bipolar, the pot, and the
spare half of the infrasonic stage's OPA2140 into the Clip pad, whose resistance changes with Clip. No new op-amp package. The knob's law is the old one within
0.04 dB from Gain 1 to 10, at 82 Hz, 220 Hz, 1 kHz and 5 kHz. `RH_GAIN=old` is the circuit before.

| Gain | hiss before, dBV(A) | after | note over hiss before | after | against Hanwell | 1 % distortion at, before | after |
|---|---|---|---|---|---|---|---|
| 1 | -58.4 | -73.8 | 30.2 dB | 45.7 | +1.2 dB | over -3 dBFS | over -3 |
| 2 | -57.9 | -70.0 | 39.7 | 51.8 | +4.3 | -4.9 dBFS | -6.8 |
| 3 | -57.5 | -66.6 | 45.1 | 54.2 | +5.3 | -10.6 | -11.6 |
| 5 | -56.5 | -61.0 | 52.1 | 56.6 | +8.4 | -18.6 | -19.0 |
| 7 | - | -55.8 | 56.6 | 58.1 | - | -25.4 | -25.5 |
| 10 | -43.9 | -43.9 | 59.3 | 59.3 | - | -38.5 | -38.5 |

(Note over hiss is small-signal. Hanwell's figure includes its own compression of the note. Its quietest measured note is 5 dB louder than ours at Gain 1. The
distortion columns are a 220 Hz tone rising from -42 to -3 dBFS in 0.6 s, stiff supply.)

**What it costs.** Q2 works 20, 14, 10 and 6 dB harder at Gain 1, 2, 3 and 5. It still sits well under its limit there, so what comes up is a little second harmonic: at
Gain 2 and -12 dBFS H2 goes from -63 to -47 dB, total distortion from 0.20 to 0.48 %.

**The four DIs' hardest picks** (0.4 s of each): R (Rnonlin) between the two circuits 0.9996 at Gain 5, 0.9998 at 7, 1.0000 at 10 (least on one DI 0.9993); loudness within
0.02 LU, third-octaves within 0.13 dB. Low settings change more: 0.9982 at Gain 3 (least 0.9947) and 0.9971 at Gain 2 (least 0.9899, the chorus lead; third-octaves within
0.31 dB, loudness within 0.05 LU). At Gain 2 and 3 each circuit against its own small-signal sound: the residual is within 0.3 dB of the old circuit's on every DI.
These rows and the distortion columns are from the committed circuit, no deck edits: laneb@0011db224 clean, overrides=none (before: expansion@965c35464).

**Forms not taken.** The second section after Q2 with an end stop (6, 10, 14 dB), or as a resistor to ground, gives most of the hiss back, but two plain linear sections cannot
then follow the old law: Gain 2 comes out 4 to 7 dB louder and reaches 1 % distortion 6 dB sooner (-10.7 dBFS). Lower resistances ahead of Q2 (a 5k pot, 340 ohm in Q2's source, a
quieter follower) gain 2 dB together. Q2's gate follower stays: without it hard picks charge the 47 nF again ("Q2's gate: a follower").

## DC on the controls: nine blocking caps (2026-12-14, the design review; applied 2026-12-16)

**What was wrong.** The op-amps' offsets and bias currents reached the pots and the Clip switch's decks as DC, so turning a knob
or moving the switch could scratch or step. Worst case (work/potdc/potdc.py: every op-amp at its sheet's maximum offset, 3.5 mV for
the OPA2134, and bias current at 25 and 85 C, by superposition; summ.py): the Master's first gang carried up to 257 mV (289 at
85 C), Clip deck B 225 mV (255), deck D 23 mV, and Clip 0 to 10 stepped 225 mV at cw. At Master 10, worst-case offset, Clip 0 to 10
was about a 10.8 V thump at the speaker.

**The caps** (each where the DC is an op-amp's offset times at most unity, so it sees millivolts; design.CLIPS Cgl / Cdv / Cpad,
MIX Cin, the cascades' and Shade's tops):
- 100 uF bipolar electrolytic (Nichicon UES, 25 V, +-20 %) in the share stage's R0s ground leg and in the drive stage's Rg leg (22 uF since 2026-12-25).
  Not 220 uF: with ten times the catalog leakage, 220 uF put 13 mV on deck B and on the Master.
- 4.7 uF polyester film (63 V, +-10 %) in series with each mixer input (CMXD, CMXR): the smallest standard value under 0.05 dB from
  41 Hz up (0.033 dB worst).
- 10 uF film in deck D's divider bottom (2.2 uF since 2026-12-25); 47 uF bipolar in deck A's R0 leg (11 uF since 2026-12-25; 50 uF, two low-leakage 100 uF back to back, since 2026-12-26: "Turning Clip").
- 220 uF bipolar ahead of the Gain and Master cascades; 1 uF film ahead of Shade.
- A tenth since 2026-12-25: 220 uF bipolar between the stage added in the Master and the Master's second gang (its offset, 1 mV at most, times 1.73).

**Result.**
- Catalog leakage: every control at 0.8 mV or less, the Clip switch's steps about 0.5 mV.
- Ten times the catalog leakage (potdc_fullcm_cg100_leak10.json): deck B 6.3 mV (7.2 at 85 C bias current), the Clip step at cw
  2.1 mV between adjacent positions and 6.8 mV from 0 to 10. That case stacks three conservative assumptions (ohmic scaling of the
  leakage to millivolts, ten times, maximum offset); a faint tick at Master 10 under that stack is acceptable, with the catalog
  figure beside it (the design review).
- In band (acchk.py): -0.13 dB at 20 Hz, 0.033 dB or less from 41 Hz, 0.0001 dB or less from 1 kHz to 20 kHz.

**The design review's conditions.**
1. Hold and loudness unmoved, else refit (limit 0.015 dB). The surrogate carries the caps in its nonlinear path exactly as the
   netlist places them (core.py: the drive and share stages' ground legs, deck D's divider bottom, deck A's R0 leg; the others are
   in the netlist's AC transfers on both sides alike). Caps in against out (work/inblock/capcheck.py, capcheck.log; Gain 3 / 6 / 10 x
   Clip 0 / 2 / 5 / 8 / 10 x Master 6 / 10, the playing set and the held chord): worst loudness 0.0034 dB, held chord 0.0024 dB,
   hold (the chord's level over 0.5-2.0 s) 0.0017 dB, tail slope 0.0034 dB/s; voice R 0.9993 or more. No refit.
2. Power cycle before and after (work/power_cycle_dcfix_*.json, Gain 5 / Master 6 and the hot corner with Clip 10, also with the op-amps at
   maximum offset): every event passes, identical before and after (power-on peak 1 mV, DC 0.7 mV or less after 100 ms, un-mute at
   3.14 s, the switch closed at 0.213-0.215 s). The mute hold did not need lengthening.
3. Worst case over temperature, part spread and leakage: above.
4. The parts list gives each cap's rating, type and tolerance, and says the bipolar electrolytics see only millivolts of bias.

## The level ladder's limits: the family's reference captures (2026-12-14, the design review's rule)

The rule: the reference set is every family TONEX capture whose distortion at natural level lies inside the range Rickhouse
itself spans from Gain 0 to Gain 10, by the sample labels' THD measure:
- a 196 Hz tone at 0.1 FS;
- the speaker terminals or the capture's output;
- 0.6-1.6 s, harmonics 2-59.

Rickhouse's own span on the staged circuit (SPICE, Gain 5 / Master 6 otherwise):

| setting | THD |
|---|---|
| Gain 1 | 0.06 % |
| Gain 2.5 | 0.06 % |
| Gain 5 | 0.67 % |
| Gain 7.5 | 4.68 % |
| Gain 10 | 33.1 % |
| Gain 10, Master 10 | 54.7 % |
| Gain 10, Master 10, Treble 10, Bass 10 | 56.9 % |

Gain 0 reads 42 % only because the output is silent: -129 dBV rms against -14 dBV at Gain 1. The reading is the numerical
residue.

The captures are UH-20's four (jfet-pre/targets) and Hanwell's thirteen (hanwell work/refs).
- Each was rendered with jfet-pre/tonex_offline.py, one capture per process (work/inblock/refs/tx.py, chains copied read-only).
- The stimulus was the THD tone, then 0.5 s of silence, then the ladder's synthetic picks, swept -12 to +12 dB in 3 dB steps.
- Each was measured with the ladder's own measure: per pick, the rms 30-60 ms after it; the steepest slope between 3 dB steps;
  the loss from the maximum to the end of every 12 dB span.
- Script: work/inblock/refs/refan.py.

The last column flags a cab: it is the small-signal 5-8 kHz level against 0.5-1 kHz, and -9 to -17 dB looks like one. A cab
lowers a THD reading, so those captures' cab-off THD would be higher; none would leave the span.

| capture | THD at natural level (%) | in the set | steepest slope (dB/dB) | worst 12 dB-span loss (dB) | 5-8 kHz re 0.5-1 kHz (dB) |
|---|---|---|---|---|---|
| superbass_trouble | 0.75 | in | -0.020 | 0.06 | +4.3 |
| jcm800_crunch | 0.99 | in | -0.163 | 1.19 | +5.9 |
| ac30 | 2.15 | in | +0.310 | 0.00 | -8.8 |
| john | 2.49 | in | -0.066 | 0.20 | +3.0 |
| full20s | 2.63 | in | -0.047 | 0.14 | -10.5 |
| be100 | 4.62 | in | -0.016 | 0.08 | -0.7 |
| fresh_crunch | 4.70 | in | -0.008 | 0.04 | +1.8 |
| astra3 | 6.48 | in | +0.002 | 0.00 | -10.1 |
| be100hg | 6.91 | in | -0.016 | 0.07 | +1.5 |
| jcm800_ten | 7.24 | in | -0.059 | 0.40 | +1.1 |
| astra3ts | 8.52 | in | -0.003 | 0.01 | -17.0 |
| plexi | 9.70 | in | -0.170 | 0.51 | -2.0 |
| superbass_jump | 14.23 | in | -0.072 | 0.58 | -11.2 |
| astra5 | 15.05 | in | -0.023 | 0.11 | -8.8 |
| recto | 20.88 | in | -0.036 | 0.39 | +0.1 |
| slo_punch54 | 24.01 | in | -0.148 | 1.46 | -9.7 |
| jtm45 | 25.36 | in | -0.032 | 0.23 | -13.0 |

All 17 are inside, which gives these limits:
- **Slope >= -0.270 dB/dB**: plexi's -0.170, minus 0.1.
- **Loss on 12 dB spans <= 1.96 dB**: slo_punch54's 1.46, plus 0.5.

Distortion class does not predict the loss: a 1 % capture loses 1.19 dB and a 25 % one 0.23. The suite will later compute the
same limits for every amp on one stimulus; where its figures differ, they become the limits.

## The time picture's limit: the mid-note dip, against the captures (2026-12-15, the design review's rule)

The measure (work/inblock/tpic.py, a kept check in the cert list): per pick, the level at +12 dB minus the level at the natural input,
minus 12, so the note's own decay cancels; in windows 10-30, 30-60, 100-160 and 380-420 ms after the pick, each against the same
difference settled at 0.8-1.2 s. The shape it guards is a level that dips and swells back while a note rings: the **mid-note dip** is a
later window below the 10-30 ms one that rises again afterwards (its depth is the smaller of the fall and the rise).

The references are the ladder's 17 captures over every 12 dB span of their sweeps (-12 to 0 up to 0 to +12), 12 picks each: 1020
pictures. Their largest mid-note dip is 0.65 dB (astra5); 70 exceed 0.1 dB. With the ladder's margin for a dB quantity (+0.5 dB), the
**limit is 1.15 dB**. Their window levels span -10.66 to +1.23, -10.09 to +1.21, -8.25 to +1.42 and -5.45 to +0.90 dB; ours must sit
inside. Our rows use the playing set and the captures the ladder's synthetic picks: the same measure, not the same notes. When the suite
runs every amp on one stimulus, its figures replace these.

## Q2's gate: a follower, and the candidates that were rejected (2026-12-15)

**The fault.** On hard picks at high Gain, Q2's gate conducts on the positive peaks. Its old coupling cap (CC2, 47 nF from the Gain
wiper, RL2 1M to ground) took that charge and held it: the gate's bias went negative for 0.2-0.4 s after every hard attack, and the
stage's gain folded. At the hot corner (Gain / Master / Treble / Bass / Clip 10, Sag 0, Shade 0), four hard picks at +12 dB over the
labels' level came out 3.1 to 4.7 dB under the natural level plus 12, with dips of 3 to 5.4 dB in the first 400 ms. The cure is
a gate drive with no memory: whatever the gate draws must come from a low impedance and charge nothing.

**The screen** (work/inblock/cand.py; hot corner, the E4 medium pick and four hard picks, po in dB re natural minus 12, and the worst
dip in the 10-400 ms time picture):

| candidate | what it is | po at +12 | worst dip | difference from today at the labels' level |
|---|---|---|---|---|
| today | CC2 47 nF / RL2 1M | -15.1 to -16.7 | -3 to -5.4 dB | - |
| A1 | larger CC2 | -14.4 to -15.8 | -2.4 to -4.9 dB | - |
| B3 | lower RL2 | -14.5 to -15.5 | -2.4 to -3.8 dB | - |
| **F** | CC2 / RL2 into a follower, its output to the gate through Rg | -12.01 to -12.08 | 0.4 / 0.2 dB | -58.1 dB rms |
| A1F | F plus 1k + 11k source split | -12.01 to -12.03 | flat | -16.4 dB |
| A2F | F plus 680R + 18.2k source, 10 uF bypass | -12.31 to -12.36 | -0.7 to -1.1 dB | -26.9 dB |
| DCG | the wiper DC-coupled to the gate through Rg, no CC2 / RL2 | -12.01 to -12.09 | 0.4 / 0.2 dB | -29.9 dB |

**F is the design**: the OPA1655 as the follower, Rg 100R (`design.Q2_F`). Its output offset is memoryless (steady po mean
+0.06 V at most), and it matches today's H2 and H3 within 0.1 dB at Gain 3, 5, 7 and 10 from -12 to +12 dB.
- Hiss, dB(A) against today (in_noise.py: .noise with the follower noiseless, the part's en(f) fitted as a^2 + b/f and added through
  the exact AC transfer; q2_noise2.log):

| setting | OPA1642 1k | OPA1655 1k | OPA1642 100R | **OPA1655 100R** | OPA1655 1R | follower and Rg noiseless |
|---|---|---|---|---|---|---|
| Gain 5 / Master 6 | +0.54 | +0.33 | +0.37 | **+0.14** | +0.12 | +0.00 |
| Gain 3 / Master 10 | +0.58 | +0.35 | +0.40 | **+0.16** | +0.13 | +0.00 |
| Gain 1 / Master 10 | +0.63 | +0.38 | +0.43 | **+0.17** | +0.14 | +0.00 |
| Gain 10 / Master 1 | +0.07 | +0.04 | +0.04 | **+0.02** | +0.02 | +0.00 |
| Gain / Master / Treble / Bass 10 | +0.05 | +0.03 | +0.04 | **+0.02** | +0.01 | +0.00 |

  The floor is the follower's own voltage noise: the rest of the noise at Q2's gate is about 17 nV/rtHz, so a 0.1 dB rise needs a
  follower under about 2.7 nV/rtHz. The OPA2134 at 2.2k was +1.13 to +1.31.
- Input range: the Gain wiper's largest swing is +-7.4 V (E5 chord hard at +24 dB, hot corner); the OPA1655 takes (V-) to
  (V+) - 2.25 = +12.75 V on +-15 V (SBOS901C), and it is phase-reversal protected. The gate's forward current through 100R peaks at
  2.47 mA at +12 dB and 7.45 mA at +24 (mean 0.156 mA); an 82 Hz tone at the rated 2.5 V peak averages 0.286 mA. The MMBFJ201's
  forward gate current rating is 50 mA (onsemi); the OPA1655 drives 100 mA.

**A1F rejected.** Splitting the source resistance moves Q2's H2 out of the family: at Gain 10, +12 dB, H2 is -44.3 dB, below every
reference capture (their lowest at +12 is -41.1; today's Q2 gives -26.7).

**A2F rejected.** Its source bypass (10 uF) stores the conduction charge instead of the coupling cap: +250 to +360 mV on the source
after a hard pick, decaying with 182 ms. The same fault with a smaller number (dips of 0.7 to 1.1 dB at 45-160 ms).

**DCG rejected.** The Gain pot's top is already AC-coupled (CGTOP 220 uF from B2) and the wiper rests at 0 V, so it looks as if
CC2 could go and the wiper could drive the gate directly. It cannot, for these reasons (DCG at Rg 100R):
- The charge does not vanish; it moves to CGTOP. The gate's forward current returns through the Gain network's DC resistance (about
  7k at Gain 10), so the wiper's DC, and the gate's bias with it, follows the pick envelope: -15 to -56 mV in the first 0.3 s of a
  hard pick at +12 dB, moving Q2's drain about 48 mV rms even at the labels' level. Against F it is -30.0 dB rms (R 0.9995) at the
  labels' level, mostly above 2 kHz (shifted harmonics), and R 0.9977 at +12; F is -58 dB from today. A plugin would have to model
  that state or carry the error.
- Power-on: B2's start-up transient charges CGTOP (gtop to +1.46 V), which decays with CGTOP times the Gain network (about 1.6 s).
  Behind CC2 the gate never sees it; under DCG it does. At Gain 5 / Master 6 Q2's drain settles within 30 mV at 4.42 s against 0.62 s
  today; at the un-mute (3.14 s) it is still 187 mV off. After a 10 V overload at the jack the drain takes 2.84 s against 1.20 s.
- A smaller CGTOP shortens the tail (22 uF: settled by 0.86 s) but keeps the envelope-following shift, shorter-lived, costs 0.1 dB
  at 20 Hz at the hot corner, and still runs milliamp gate pulses through a wiper contact.

**Subsonic stress** (subsonic.py; today's coupling, which F keeps; hot corner): a 1 V, 40 ms thump at the jack puts 0.976 V below
30 Hz at the power stage's input and 11.6 V at the speaker (23.9 V full band); a 10 V peak 82 Hz burst, 0.865 V and 10.2 V. Q2 is
back within 3 mV (gate) and 30 mV (drain) 1.0 and 1.2 s after the burst. From the jack to the power stage, -18.9 dB at 20 Hz and
-32.8 dB at 10 Hz re 1 kHz at Gain 5 / Master 6.

**CGTOP's leakage** (220 uF bipolar electrolytic; leakage modeled as 152k / X across it, B2's offset at 0 or +-3.5 mV, the
OPA2134's limit; DCG, which is the worst case, since F's gate does not see the wiper's DC at all):

| leakage | B2 offset | wiper DC over Gain 0-10 | Q2 drain span | largest step between Gain numbers |
|---|---|---|---|---|
| x1 | +-3.5 mV | 0 to 0.03 mV | 0.7 mV | 0.00 mV |
| x10 | +-3.5 mV | 0 to 0.32 mV | 6.3 mV | 0.05 mV |
| x100 | +-3.5 mV | 0 to 1.75 mV | 34.9 mV | 0.58 mV |

On the Gain pot itself that is the DC a rotation can scratch with: under 2 mV at a hundred times the guaranteed leakage.

## J201 parts and Q2's bias (2026-12-23)
**The model** (2026-12-24). Every J201 is the family's measured card J201MX, a subcircuit in `models.lib`. The vendor's level 1 card, used before, stops dead at its threshold and turns into the flat part of its
curve too sharply: at Vds = Vgs - Vto it passes 100 % of the saturated current, the real part 92 % (Vishay's J/SST201 output curves). Far above threshold both agree within 0.3 %, from 0 to 70 C: ngspice's level 2 has no
temperature scaling, so `netlist.cards()` scales beta (1.01^(-0.5 dT)) and the threshold (-2.5 mV/K) itself. Rest points and the driver pair's largest output did not move (its peaks by 0.7 % at most), because every
gain stage rests at least 7.6 V above the knee. `RH_JFET=vendor` builds the old card, for comparison only.

A J201's sheet allows IDSS from 0.2 to 1.0 mA and VGS(off) from -0.3 to -1.5 V. The netlist's card is one typical part. Every J201 position
is therefore checked at rest over an accept window and over 0 to 50 C ([`stages.py`](verify/stages.py), part of the selftest).

**The accept window.** Each part is measured with a 9 V battery, a meter and two resistors: drain to +9 V, gate to the battery's minus,
source to the battery's minus through 1.00k, then through 10.0k. Vs1 and Vs2 are the voltages across the resistors, I1 and I2 the currents.
- beta = ((sqrt I1 - sqrt I2) / (Vs2 - Vs1))^2 and |Vp| = Vs1 + sqrt(I1 / beta). The card's part reads Vs1 0.205 V and Vs2 0.420 V.
- Accept: beta 0.92 to 1.66 mA/V^2, |Vp| 0.30 to 1.15 V, and beta |Vp|^2 (the IDSS) 0.2 to 1.0 mA.
- The third line is this amp's addition to the family's window. Without it the window's own corners would be parts with an IDSS of 0.08 mA or
  2.2 mA, which no J201 inside its sheet has; those two corners are shown by the check but not judged.

**Q2's bias is stiff** (2026-12-27). Until then Q2's source node hung on 6.04k with a capacitor across it. A hard pick drives Q2's gate far enough that its mean current changes, the capacitor charges, and Q2 stays off its working point for
tenths of a second: with everything at the hot corner a hard pick sank by up to 1.56 phon between 20 and 100 ms after its attack (limit .7). So the node is now held by a follower (the spare amplifier of Sag's OPA4140) through 150 ohm. Of 28 picks the worst now sinks by .54 phon between 20 and 100 ms and by .59 in the first 20 ms (engine, at the microphone; .37 and .36 at the speaker's terminals). On the recorded riff, at the terminals, netlist and engine both read .20.
- The 150 ohm is a part, not a leftover. It sits in series between the follower and the 3.9 uF at the source node and keeps the follower stable: its loop has 67 degrees. At the source node it makes 138 ohm at 20 Hz, 131 at 100 Hz and
  39 at 1 kHz. The unbypassed 590 ohm still sets the gain.
- With it the drain resistor went from 68k to 82k, the source resistor from 680 to 590 ohm, the gate's leak from 1M to 180k (with 47 nF the low cut the old source leg made) and the stagger's amplifier from x 1.604 to x 1.464, which takes the added gain back.
  Against the stage before, at the default knobs: 20 Hz +.4 dB, 41 Hz +.4, 82 Hz .0, 200 Hz -.25, 500 Hz -.1, treble within .05.
- The last pair's gate resistor went from 1M to 680k. When a loud low note stops, Q2 clips one-sided for a few milliseconds, and the 10 nF into that gate held the shift under the next note: 1.10 dB at worst, where 1.0 is allowed. With 680k it is .67 dB at worst (engine, Clip 7; at Clip 5 the engine reads .64 and the netlist .63), and the bass it costs is in the 180k above.
  The 680k is chosen for that recovery alone, 6.8 ms with the 10 nF where 1M made 10. It is not there for gate current: that gate draws none, not even at full drive (the pair's source follows it).

**The price: Q2 no longer adjusts itself.** With a resistor in the source, a part that wants more current raises its own source and settles. A held node doesn't let it. So the trimmer is no longer a refinement:
- **Setting it is compulsory.** With the trimmer left where the typical part wants it, the eight J201s of the accept window rest anywhere from .5 to 21 V. As it comes from the bag, at mid travel, the fault can't be missed with most parts. A typical J201 rests at 20.8 V: 8 dB quieter at Gain 3, 1 to 2.5 dB at Gain 10, with the second harmonic at -19 dB of the note. At the window's ends the drain sits on a rail (22.0 or .9 V) and the amp is 25 to 80 dB quieter at Gain 3, 1 to 64 dB at Gain 10. One end (beta .92, 1.0 mA) rests at 8.0 V and loses only .1 to .4 dB, so the meter is the test, not the ear.
- It works from a 10 V shunt reference (LM4040-10), not from the rails. The drain moves 5.7 V for each volt at the wiper, and a trimmer between the +-15 V rails would have carried the regulators' drift straight into it.
- The reference also feeds a fixed 54.9k, so that the trimmer's 10k only covers what the accept window needs: the end parts want .2 and 7.1 V of its 10, and one turn of 25 is 2.3 V at the drain. The two 1 uF films keep the rails' hum and the reference's noise
  out (the reference alone: 62 dB under the amp's own hiss with Gain and Master at 10).

**Why there is still a diode.** The threshold moves 2.5 mV per degree. The follower's input returns through 6.04k to one 1N4148 drop under ground, and that drop falls about 2 mV per degree, so the two nearly cancel. With a fixed voltage in its place the drain
would run from 13.4 V at 0 C to 9.3 V at 50 C.

**What moves it after the setting** ([`q2rest.py`](verify/q2rest.py)). The limit is .38 V, from the sound: .8 V at the drain moved the distortion by up to .66 points, the even harmonics by 1.04 dB and the loudness by .15 LU (default knobs, 196 Hz, three levels);
allowed are .5 points, .5 dB and .3 LU, and the even harmonics get there first.
The rule for Q2's harmonics has two halves: the even part may move by .5 dB, or by 1 % of the amplitude of all harmonics together, since a part that small beside the rest isn't heard. With Gain, Master and Treble at 10 and Bass at 0 the second half decides:

| level | even harmonics, for .38 V either way | share of all harmonics |
|---|---|---|
| 0 dB (0.16 V peak) | -1.27 / +1.09 dB (they stand 44 dB under the note, all harmonics together at 49 %) | .16 / .19 % |
| +6 dB | -.59 / +.58 dB | .32 / .36 % |
| +12 dB | -.42 / +.43 dB | .76 / .86 % |


| what | V at the drain |
|---|---|
| the J201 itself, 0 to 50 C, the worst of eight parts | .28 |
| the +22 V over temperature | .14 |
| the two resistors that set the +22 V | .10 |
| the bias network's own resistors | .09 |
| the setting, .1 V of dial (assumed) | .10 |
| the reference over temperature, 100 ppm/C | .07 |
| the meter, .5 % (assumed) | .06 |
| -15 V, 2 % | .04 |
| the reference's aging, 120 ppm in 1000 h (typical) | under .01 |
| **root-sum-square** | **.37** |

- **The +22 V's share is our assumption.** The regulator's sheet gives 1.200 to 1.240 V at 25 C and 1.180 to 1.260 V from -40 to 125 C with line and load. The first spread is trimmed out. We spread the rest evenly over temperature: .63 % for 25 C. The sheet has no such row,
  and its aging is not in the sheet, so it is not in the sum.
- All of it at once in one direction would be .88 V. That is about 2 dB of even harmonics, printed for information.

**Setting it, once, at room temperature.** Test point TP2 is Q2's drain. Switch on, wait about five minutes with the guitar unplugged, and turn TQ2 until TP2 reads 11.2 V, give or take .1, on a 10 Mohm meter. That is the 11.3 V of the design: the meter's 10 Mohm loads the 82k and takes .09 V off (11.30 to 11.21 V in the netlist; a 1 Mohm meter would show 10.46). A few minutes of warming matter less: with the parts 15 C warmer the same setting reads 11.15 V.
- **If a contact is lost:** the amp gets quieter and nothing is overloaded (196 Hz at three levels, 0 / +6 / +12 dB, Gain 10 and Gain 3, against the circuit before; the whole netlist on stiff rails).

  | Lost | Drain at rest, typical J201 | Level at Gain 10 | At Gain 3 |
  |---|---|---|---|
  | The trimmer's wiper | 11.4 V | -.05 / -.05 / -.02 dB | -.12 / -.12 / -.11 dB |
  | The same, at the accept window's ends | .5 to 21.1 V | -.6 to -35 dB | -3.8 to -42 dB |
  | The reference (open) | 15.9 V | -.29 / -.24 / -.28 dB | -1.7 / -1.7 / -1.6 dB |
  | The reference (short), or its feed | -.2 V | -35 / -30 / -24 dB | not read |
  | 54.9k | .6 V | -1.7 / -1.0 / -.7 dB | not read |
  | 20k | -.3 V | -40 / -35 / -23 dB | not read |
  | The trimmer's end at the reference | .2 V | -22 / -12 / -2 dB | not read |
  | The trimmer's end at ground, 15k or 6.04k | 22.0 V | silent (-78 dB or less) | not read |
  | The follower's output or its 150 ohm | 22.0 V | -71 / -50 / -23 dB | -87 / -86 / -84 dB |
  | The diode (open) | -1.3 V | -21 / -16 / -10 dB | not read |
  | The diode (short) | 22.0 V | -32 / -17 / -4 dB | not read |
  | The 3.9 uF at the source | 11.3 V | -.08 / -.07 / -.04 dB | not read |

  The largest gate current is 8.1 mA, with the diode open (Q2's source goes to -6.4 V); the J201 takes 50 mA. In every other row it is .2 mA or less.

## Sag: the driver pair's tail droops with the speaker's voltage (2026-12-24, updated 2026-12-29)

**2026-12-29 update (voltage sense):** Sensing speaker current (`sk`) deepened Sag as a held chord decayed because the speaker's impedance drops at low frequencies once upper harmonics die out, causing the tail to decay faster (`-0.63 -> -1.16 dB/s`) and steady level to drop `-5.0..-5.3 dB`. `RDP1` and `RDP3` now sense the LM3886 output voltage `po` directly (`RDP1 = RDP3 = 499k`, `RDP2 = 49.9k`, `RDP4 = 24.9k`, `RDP6 = 10.5k`; same `79 ms` filter and `OPA4140` quad, zero added parts). Steady level now drops `-2.4..-2.7 dB` at Sag 10, held-chord tails sustain longer (`+0.18..+0.30 dB/s`), `pump_fx` wet gain drops from `+1.33 dB` to `<= +0.04 dB`, and worst-case quad DC offset at Sag 10 drops 30x from `+0.90%` to `+0.03%` of driver tail current (`offset_dc.py`, `stageloop.py` `DPA 64.2°`, `DPB 58.0°`, `DPC 64.4°`).

**Why not in the power supply.** Until now Sag was a 0-10 ohm rheostat in each of the chip's rails. It measured almost nothing: Gain 10 / Master 10, Sag 10: 0.37 dB of squash and 0.63 dB of loudness, against the family's
rule of 1 dB for each quarter of the knob. The driver pair ahead of the chip clips first, and its rails are regulated, so its ceiling never moved. More resistance does not cure it (20 ohm: 1.07 dB in all) and costs heat.

**The circuit.** Originally the speaker's current was read at the 0.22 ohm sense resistor (replaced on 2026-12-29 by reading the speaker's voltage at `po`, above), rectified, smoothed with 79 ms (RDP5 x CDP2A and CDP2B), scaled by the knob and sent through 18.7k into the pair's sources. That takes away tail current, so
the ceiling falls as a supply's would. The more the speaker is driven, the lower the ceiling, from the softest note up; there is no threshold.
- Three amplifiers, not two. With one amplifier after the rectifier and the knob as a plain divider behind it, that amplifier has to give the whole droop at every setting. It sat at its rail for 83 % of a loud riff at Sag 5, so the
  droop was a fixed amount and did not follow the playing. The squash figure did not show it. `sagfast.py hand planted` keeps that circuit as the fault the check has to catch.
- The knob is one ordinary 10k linear pot: from its start to the wiper it is the last amplifier's feedback, from the wiper to its end, with 47.5k across, it stands in series with the 18.7k. So the droop goes as
  x / (18.7k + ((1 - x) 10k || 47.5k)), slower at first, and the four quarters come out even.
- How strong (2026-12-25): with 2.43k into the last amplifier and 10k across the pot's end, Sag 10 squashed a held chord more than either sibling amp's supply knob does, and up to 60 % of the travel's effect lay in its first half.
  With 3.48k and 47.5k the top is where theirs is and the first half has 58.7 % at worst (the engine's figures, over its settings; limit 60). The default moved from Sag 2 to 3: the same sound within 0.02 LU.
  The whole amp in ngspice on its transformer supply agrees with the engine within 0.03 dB (a held chord against Sag 0: how much quieter over 0.6 s, and the squash):

| Gain / Master | Sag 5, ngspice | engine | Sag 10, ngspice | engine |
|---|---|---|---|---|
| 5 / 8 | -1.39, 1.37 dB | -1.38, 1.37 dB | -2.95, 2.91 dB | -2.93, 2.93 dB |
| 8 / 10 | -1.67, 1.57 dB | -1.65, 1.58 dB | -3.47, 3.33 dB | -3.44, 3.35 dB |

- At Sag 0 the last amplifier stands at 0 V behind 27k. That loads the pair's sources a little: the amp is 0.04 to 0.07 dB quieter than without the circuit at Gain 5 / Master 6 and otherwise the same (R 0.99999); of the
  third octaves within 60 dB of the whole, none moves by more than 0.18 dB there, and none by more than 0.07 dB at Gain 10 / Master 10.
- The OPA4140 for its offset: 0.22 mV at most over temperature moves the tail current by 0.9 % at Sag 10 (`offset_dc.py`). An OPA1642's 3.5 mV would move it by some 14 %, about 1.3 dB of loudness from amp to amp.
  None of it reaches the speaker as DC: two capacitors stand between.
- The time is the same at every setting. A real supply's would grow with its resistance; an even knob and an exact Sag 0 count for more.

**What it does** (2026-12-25, the engine, 120 V; against Sag 0; squash = the first 30 ms of a held chord over the rest, loudness = the riff's louder half):

| Gain / Master | Sag 2.5 | Sag 3 | Sag 5 | Sag 7.5 | Sag 10 |
|---|---|---|---|---|---|
| 10 / 10: squash, loudness | 0.74, -1.3 dB | 0.90, -1.5 dB | 1.57, -2.5 dB | 2.44, -3.7 dB | 3.38, -5.0 dB |
| 5 / 10: squash, loudness | 0.74, -1.1 dB | 0.90, -1.3 dB | 1.54, -2.1 dB | 2.37, -3.3 dB | 3.26, -4.5 dB |
| 5 / 6: squash, loudness | 0.39, -0.3 dB | 0.48, -0.4 dB | 0.83, -0.6 dB | 1.33, -1.0 dB | 1.93, -1.5 dB |

- Nothing swells back in a held note (0.00 dB more than at Sag 0). The mains hardly matters: with the resistors of 2026-12-24 Sag 10 gave 4.30 dB of squash at 108 V and 4.44 dB at 132 V.
- No amplifier of the circuit reaches its limit (`sagfast.py hand`, 2026-12-25): with the playing 12 dB over the usual at Gain 10 / Master 10, 9.1 V are left. With held square-like tones at 132 V, the most current any setting of the
  preamp can cause, 9.0 V are left, and 8.4 V with a 4 ohm speaker connected by mistake.
- Eight strums a second: the level settles by the third strum and does not climb back by more than 0.03 dB. A soft note, 60 dB under the chord,
  right after a loud one, Sag 10, Gain 5 / Master 10: 3.2 dB down for the first 20 ms, 0.6 dB at 100 ms, 0.2 dB from 200 ms on (the engine).
- Hum of the whole amp, everything at 10 (`supply_hum.py`, 2026-12-25): Sag 10 against Sag 0 +0.2 dB in all, +0.1 dB(A).
- The droop follows the playing where the amp still does (resistors of 2026-12-24; the last amplifier now gives 0.70 of these voltages for the same current): at Gain 5 / Master 10, Sag 2.5, the last amplifier gives 1.56 V for a loud chord, 1.42 V 12 dB softer and 0.73 V 24 dB softer, 2.4 to 2.5 V per ampere. At Gain 10 the
  amp is saturated for all three and draws the same current.

**Faults** (2026-12-25, today's values: one part broken, Gain 10 / Master 10, a loud chord, 132 V; the level 100 to 400 ms into it). A row passes if the amp plays on, or if it falls silent without DC or the DC detector (1.09 V)
mutes it before harm. None trips the detector; the most it sees is 0.18 V (0.14 V with nothing broken):

| broken | Sag 0 | Sag 10 |
|---|---|---|
| the rectifier's amplifier dead at +14 V / -14 V | as it was / as it was | silent, no DC / no Sag, 1 dB louder than Sag 0 |
| the smoothing amplifier dead at +14 V / -14 V | as it was / as it was | no Sag, 1 dB louder than Sag 0 / silent, no DC |
| the last amplifier dead at +14 V / -14 V | silent, no DC / 0.9 dB louder | silent, no DC / no Sag, 1 dB louder than Sag 0 |
| rectifier diode open / shorted | as it was / as it was | no Sag, 0.6 dB louder than Sag 0 / no Sag |
| the other diode open / shorted | as it was / as it was | 1.2 dB less Sag / no Sag |
| the time's 120k open | as it was | 8 dB quieter |
| one of the time's two 0.33 uF open / shorted | as it was / as it was | as it was / no Sag |
| the pot's wiper open | 2 dB quieter | 2.2 dB less Sag (the same level as at 0) |
| the pot's track open at the start / at the end | 15 dB quieter / as it was | 13 dB quieter / 2.8 dB less Sag |
| the 47.5k open / the 100k open | as it was / as it was | as it was / 0.3 dB quieter |
| the 3.48k open / shorted | as it was / as it was | no Sag / silent, no DC |
| the 18.7k open; the clamp diode shorted | as it was | no Sag |
| the clamp diode open | as it was | as it was |

- The last amplifier dead at +14 V at Sag 0 has no solution with the chip's own macro (every solver set stops where the chord begins). With the chip as a plain gain of 21 that clips at 28 V, which meets the whole amp within
  0.5 dB with nothing broken, it is silent: -95 dBV, nothing at the detector.
- The time has two capacitors in parallel (2026-12-24) because of the open one. As a single 0.68 uF, open, with 30 to 100 pF of wiring left, the whole amp gave no result in the simulator, and Sag's circuit alone (Gear, 20 ns
  steps) could not settle it: it does not ring by itself, but the loop through the amp is not in it. With two, one open leaves 40 ms.
- DDP3, a diode from ground to the last node, is there for the amplifier dead at -14 V: without it that amplifier raises the pair's tail so far that a loud chord leaves 1.5 to 2.0 V at the detector.

## Leakage at 70 C, the audio half (2026-12-23, 2026-12-25)

**Every part has a figure, or the run stops** (`hotparts.py`, `spice/leak.py`): each diode, LED, transistor, MOSFET gate, JFET and op-amp input in a hot deck has its sheet's largest leakage or input current, or stands on a written list with the
reason (the LM3886, the op-amps' own steering diodes, the LM4050 reference, the VOM1271). Every capacitor is in too, at its insulation's bound ("Film capacitors' leakage"; an electrolytic by its series' CV figure, times 3.5 at 70 C), and the run
prints which are left out and why: C0G, and what isn't a part. At 70 C the figure is the larger of the line between the sheet's two temperatures (log scale) and a doubling every 10 C from the 25 C maximum, but never
more than the sheet's maximum at a hotter temperature. The whole amp's DC with all of them in, each from nothing to its maximum, the worst set for each reading:

| node | moves by | |
|---|---|---|
| Q1 gate | +178.7 / -224.8 mV | of 2.18 V: the guard's two diodes and the gate reference's 10 uF |
| Q2 gate | +0.1 / -0.1 mV |  |
| Q2 drain | +4.6 / -8.2 mV | of 11.2 V |
| Clip pair's input | +0.1 / -0.0 mV | its follower drives it |
| Clip's output | +4.0 / -2.5 mV | at Clip 11: the 100 nF, its op-amp and the strings' LEDs |
| Shade JFET gate | +3.3 / -12.4 mV | of -0.64 V: the envelope's diode |
| Shade envelope | +1.0 / -16.4 mV |  |
| driver pair's gate | +1.5 / -0.0 mV |  |
| Sag's output | +2.7 / -17.8 mV | at Sag 10 |
| speaker | +0.07 / -0.07 mV |  |

Read again on 2026-12-27 with the J201s themselves at 70 C, at Clip 0, 6 and 11 and Sag 0 and 10. Q1's gate moves mostly because its two guard diodes needn't leak alike. A shift of 179 mV there changes the amp's gain by 0.02 dB.

The hand table of 2026-12-23, with the figures of that day:

| node | impedance | leakage into it | error | consequence |
|---|---|---|---|---|
| Clip pair and driver gates | 1 M | 2.3 nA | 2.3 mV | none: under 0.5 % of Vp |
| Q5's gate | 500 k | 2.3 nA | 1.2 mV | none: Shade's rest is set to 100 mV |
| Shade's envelope | 30.1 k | 0.39 uA (the detector's 1N4148, reversed) | 12 mV | none: under 3 % of the threshold (58 mV with the old 150 k release) |
| Shade's rectifier input | 10 k | 14 nA (its BAV199 pair) | 0.14 mV, times 34 at its output | none: 5 mV against a 0.5 V threshold. With 1N4148s here (0.39 uA) the cut could start 2.5 dB early |
| tail splits | 0.55 k, 0.78 k | 56 uA (100 uF / 16 V electrolytic, 0.01 CV, times 3.5 at 70 C) | 44 mV at most | none: 0.3 % of the tail |
| Q2's source leg | 0.15 k | 3.9 uF film | none | none |

The film capacitors that hold DC next to a control are polypropylene, from the audit of 2026-12-15.

## The protection at 70 C, and when the speaker switch closes (2026-12-23)
**The rule** (the family's): at 70 C, with every part's sheet-maximum leakage at once, a transistor that must be off carries under 1 % of its on-current, its base
moves 0.2 V at most, and no base is open. `offstate_rh.py` checks every transistor of the protection in each state of rest: playing, just switched on, latched.

**What was wrong.** The MMBT5551's sheet allows 3.2 uA of collector-base leakage at 70 C, and this chain ran on megohms. Leakage alone could light the switch's
LED at power-on or after a short had latched it open: the switch could close when it must not.

**The change.** Every transistor of the protection and of the mute is a BC846B or BC856B (onsemi, 15 nA at 25 C, 0.12 uA at 70 C, 65 V), the types UH-20 uses, and the
resistors their leakage flows through come down. UH-20's values belong to other positions, so the resistors are this amp's own:

| part | was | is | why |
|---|---|---|---|
| RPDL, RPDB (delay, base feed) | 1M, 2.2M | 432k, 392k | 25 uA of base feed against 0.12 uA of leakage |
| RPDF, CPDF (DC detector) | 47k, 22 uF | 22k, 47 uF | the negative side sinks the larger feed through RPDF; the same 1 s |
| RSCB, RSM, RSHB, RBLD, CSM (latch) | 4.7M, 4.7M, 1M, 1M, 2.2 uF | 1M, 470k, 82k, 68k, 10 uF; since 2026-12-25 511k, 280k, 48.7k, 40.2k, 10 uF | the same, for the latch's two transistors; RBLD low enough that the latch lets go after 7 s off, as before |
| RQC (mute's collector) | 150 | 220 | the BC856B's 100 mA |
| DM8A, DM8B (mute supply) | 1N4148 | 1N4007 | about 65 V reversed at 132 V mains |

**2026-12-25, the family's new leakage rule** ("Leakage at 70 C, the audio half"): the BC846B's leakage at 70 C counts as 0.34 uA now, not 0.12.
- QSC, which keeps the latch off, failed twice: its base moved 0.33 V (limit 0.2), and the leakage was 1.4 % of the current it carries (limit 1). With the latch's four resistors above it is 0.17 V and 0.86 %. The latch still holds and lets go after 7 s.
- **Open:** QPD1, QPD2 and QHD leak 1.6 % of the 22 uA the delay feeds them. The cure is the delay's divider at 0.56 of its values (242k, 220k, and about 3.9 uF): 44 uA. It comes with the family's switch block.
- **Open: the switch's LED.** With its drive off, QPDR and QPDS leak 0.68 uA through the VOM1271's LED, which stands at 0.95 V. The sheet gives no current under which the part is off. The model's 1 uA is the family's assumption (Vishay's own model has 0 A), and
  0.68 uA is just under it. If the part needs 0.1 uA, the switch doesn't open within 2.9 s of a fault. With 47k across the LED the same leakage makes 0.03 V, and the switch opens at once on either assumption. The 47k also comes with the block.
  Until then every opening time of the hot amp in this file is open.

**Room before a mute, at 108 V (2026-12-25; calculated on the supply, the chip and the speaker, not on the whole amp).** Two levels can mute the amp: the two main reservoirs (trip at 16.86 V on the + side and 16.82 V on the -, 16.59 to 17.08 V at the corners, below) and
the small store off the windings that keeps the LM3886's pin 8 un-muted (the sheet's 0.5 mA). Nothing senses a regulator. Everything at its worst together: reservoirs and that store's capacitor at -20 %, the chip's largest quiescent current,
the windings at their highest resistance (0.43 ohm a half: 0.25 nominal, assumed because the maker gives none, the primary's share, 100 C and 10 % added), the Master at 10 with a clipped tone, 1 kHz into 6.4 ohm or 300 Hz into the speaker:

| | steady loud playing (at least 1.5 V) | lowest in a 40 ms loss of the mains (at least 0.25 V) |
|---|---|---|
| 6.4 ohm, Sag 0 | 21.55 V, room 4.5 V | 17.51 V, room 0.43 V |
| speaker, Sag 0 | 21.78 V, room 4.7 V | 18.07 V, room 1.0 V |
| 6.4 ohm, Sag 10 | 22.83 V, room 5.8 V | 20.92 V, room 3.8 V |
| pin 8, cold | 1.42 mA, room about 9 V | 0.74 mA, room 2.4 V |
| pin 8, 70 C, every leakage in | 1.14 mA | 0.62 mA, room 1.2 V |

The two figures for the 40 ms loss at pin 8 are simulated on the mute's own network.

**The trip was 17.55 V until then,** chosen with the winding at its nominal value. With the highest, the 40 ms loss at Sag 0 ends under that level, so the amp would have muted there. What each level leaves, with the trip at the worse of its corners:

| trip, V | 16.0 | 16.4 | 16.6 | 16.8 | **the fixed parts (16.86 / 16.82)** | 16.9 | 17.0 | 17.1 | 17.4 | 17.55 |
|---|---|---|---|---|---|---|---|---|---|---|
| room in the 40 ms loss, V (at least 0.25) | 1.28 | 0.88 | 0.68 | 0.47 | **0.43** | 0.37 | 0.27 | 0.17 | -0.14 | -0.29 |
| the 15 V rails when the chip is silent, after loud playing, V, regulators that need 2 V | 13.3 | 13.7 | 13.9 | 14.1 | **14.1** | 14.2 | 14.3 | 14.4 | 14.7 | 14.8 |

**How far the trip can be off** (`mute_block.py`, `corners`; every cause at its worst, all with one sign, mV at the reservoir):

| | comparator: 4 mV of offset, 50 nA into each input's resistance (both the -40 to 85 C limits) | reference: 11 mV from -40 to 85 C (A grade), hysteresis, ageing, its current | resistors: 0.1 %, 25 ppm/C over 45 C, 0.1 % of ageing, the two arms apart | all, V |
|---|---|---|---|---|
| + reservoir | 30 | 94 | 90 | 0.21 |
| - reservoir | 38 | 94 | 105 | 0.24 |

**Two trimmers went.** Set by the builder, they left each level as good as his meter: with 0.5 % on every reading up to 0.39 V off, with 0.1 % 0.19 V. The resistors were 0.1 % parts already; the fixed parts do nearly as well as the good
meter, and there is nothing to set wrong. The reference is the LM4050's A grade: TI's sheet (SNOS455H, 5.6) limits it to 11 mV from -40 to 85 C, and prints 24 mV for the B grade, more than for the C.

- The lower end is set by the +/-15 V regulators. The rail falls 0.5 V more in the 5 ms the mute takes (pin 8's current gone; Sag 0, playing). What the regulators need across them at their 97 mA, for 100 mV off the output, typical, read
  from the curves between 20 and 200 mA:

  | junction | LM317: TI SLVS044Z Fig. 6-18, onsemi LM317/D Fig. 10 | LM337: TI SNVS778F (LM337-N) Fig. 5-4, onsemi LM337/D Fig. 8, ST DocID2167 Rev 5 Fig. 6 |
  |---|---|---|
  | 0 C | 1.7 V | 1.75 V |
  | 25 C | 1.6 V | 1.65 V |

  The LM337's three curves agree (they are drawn at 5 V out). TI's own LM337 sheet (SLVS047L) has no such curve. No sheet gives a maximum; all specify the parts from 3 V up. The 2 V in the table is the typical part at 0 C and 0.25 V more.
- **A regulator that needs the full 3 V is not heard** (2026-12-25). `switch_mains.py worstrest worstloud`, the whole amp with everything against the mute: 108 V, reservoirs 20 % low, the windings at their highest, the chip at its
  maximum supply current, both 15 V regulators needing 3 V, the trip at its lowest corner, Sag 0.

  | the mains lost | at rest | 220 Hz, 21 V peak, Gain, Treble, Bass and Master at 10 |
  |---|---|---|
  | rails trip the mute | 458 ms later, at 16.57 V | 60.7 ms later, at 16.61 V |
  | mute closed | 125 ms after the loss, by pin 8's own fast supply | 1.4 ms after the trip; the reservoir at 16.54 V |
  | 15 V rails when it closes | 15.00 V | 13.53 V |
  | speaker, loss to trip | silent | within 0.039 dB of the same amp with ideal regulators, cycle by cycle; the difference 43 dB under it |
  | speaker, trip to mute closed | silent | the difference 24 dB under it, for 1.4 ms |
  | speaker, after | 0.01 mV | the note's own decay for 50 ms (within 0.04 V of the reference's), then 3.85 mV at most (limit 8.9) |
  | speaker's switch | closed to the end of the run | closed to the end of the run |

  For the solver, the loud rows' rail comparators switch over 2 mV and not the 0.2 mV of their card: with 0.2 the run stopped at the trip. 2 mV is well inside the 4 mV of offset the trip's corners already allow. The row at rest ran with 0.2 mV.
- **These two rows show the mute, not the switch's opening.** The switch stays closed to the end of both (0.6 and 1.1 s after the loss) because the present circuit has no mains sense, and they ran without leakage. The opening after a loss, at 70 C with every
  leakage in, waits for the family's switch block.
- The time to open the speaker's switch is no limit, on the family's figure. With the chip silent the reservoirs take 270 ms from the trip to 11 V at a trip of 16.0 V, and longer from any higher one: 4.9 times the 54.9 ms the family's switch takes at its slowest (at least
  1.25). An amp whose mute has failed takes 58 ms from 16.0 V and about 66 ms from 16.8 V (a fault, for the record only).
- The comparators decide correctly throughout: with both reservoirs, or only one, falling at 10 or 100 V/s, 0 and 70 C and regulators that need 1.7, 2 or 3 V, the block trips once, within 0.03 V of its level, with its reference at 2.50 V, and holds until
  the reservoir is under 5.1 V. It lets go at 20.7 V.
- The switch's LED runs from the reservoir through 1.5k: about 9 mA at the trip. `switch_corner.py` holds the switch closed at 16.5 V, under the lowest trip.
- The +22 V rail of the JFETs comes from the doubler: the same row prints it at the trip and at the mute.

**Known limit: a dropout of the mains in the first seconds after the amp comes on.** Pin 8's current follows a 10 uF capacitor that charges through 1M. Until it stands above some 11 V (about 8 s after switch-on, 11 s with the parts at
their limits) a 40 ms loss can take the current under the sheet's 0.5 mA, 0.43 mA at the lowest calculated corner from 9 V, and an LM3886 at the edge of its sheet mutes; it comes back by itself in a second or two, as the capacitor goes on charging. A smaller
charge always means less current, so this errs towards muting: a loss that lasts mutes such an amp sooner (32 to 40 ms from 9 V, against 65 to 72 ms when settled), never later.

**The power-on hold.** The lower RPDL made the switch close 0.053 s after power-on (0.175 s before), while the rails still rose. Now 0.47 uF (CHD) and 1M (RHD) from the
regulated +15 V rail hold one more BC846B (QHD, 270k across its base) on the Darlington's base until about 0.9 s. What is played never moves that rail, so nothing the reservoir
does can open the switch through it. DHD, a 1N4148 from ground to CHD's own end, empties CHD as fast as the rail falls, so that after an interruption the hold is there again; through
the 1M alone that would take a second. `switch_corner.py` holds it to: not before 0.175 s at the fastest corner; closing at 108 V, 0 C and the lowest gain; staying closed with the reservoir
at 16.5 V, under the mute's lowest trip; open again for 0.175 s or more when the rails return after 0.1 s at zero.

**Rejected: a zener under the Darlington.** It delayed the closing with one part. But then a trip opened the switch at 7 V on the delay node, the fault current stopped, and the
node never came down to the 0.65 V at which the short detector latches: the amp would have closed into the short again and again. `latch_dc.py` only printed its rows then; now it judges them.

## Hum at the speaker (2026-12-27)

Nothing playing, the real supply, every line of 60 Hz up to 1020 Hz (`supply_hum.py lines` and `heard`, commit be8306d; Clip 0, Sag 3, Reverb 0, the tone knobs at the defaults). Each is set against the hiss in the third octave it lies in and against the threshold of hearing
1 m from the speaker. A line counts only if it is within 10 dB of both. None of the 34 does, nor any of the 51 at three quieter settings (below the table); the nearest to being heard, 120 Hz at Gain 10 / Master 10, is 32 dB under the threshold. These tables leave the +15 and -15 V rails without ripple; with it, see below the second one.

| Line, Hz | threshold, dB SPL | Gain 8 / Master 5.3: hum, dBV | over the hiss, dB | over the threshold, dB | Gain 10 / Master 10: hum, dBV | over the hiss, dB | over the threshold, dB |
|---|---|---|---|---|---|---|---|
| 60 | 38.9 | -116.1 | -26.6 | -64.0 | -95.2 | -27.1 | -43.1 |
| 120 | 22.9 | -123.3 | -38.7 | -55.2 | -100.6 | -39.1 | -32.5 |
| 180 | 16.1 | -132.7 | -46.9 | -57.8 | -109.8 | -47.8 | -34.9 |
| 240 | 11.9 | -138.7 | -53.3 | -59.7 | -115.7 | -54.4 | -36.7 |
| 300 | 9.2 | -143.2 | -58.7 | -61.4 | -120.1 | -59.9 | -38.3 |
| 420 | 5.8 | -150.6 | -67.3 | -65.4 | -127.4 | -68.5 | -42.2 |
| 600 | 3.3 | -161.7 | -81.1 | -74.0 | -138.3 | -82.4 | -50.6 |
| 1020 | 2.5 | -171.3 | -93.6 | -82.8 | -146.9 | -94.2 | -58.4 |

At low Gain there is less hiss to hide a line, so every line was looked at there too; the two strongest are shown (Sag 0). They stand closer to the hiss and further under the threshold:

| 60 / 120 Hz at | hum, dBV | over the hiss, dB | over the threshold, dB |
|---|---|---|---|
| Gain 0 / Master 0 | -115.4 / -125.2 | -15.3 / -25.7 | -63.3 / -57.1 |
| Gain 0 / Master 10 | -109.5 / -118.8 | -18.6 / -31.2 | -57.4 / -50.7 |
| Gain 3 / Master 2 | -115.3 / -125.1 | -15.5 / -26.2 | -63.2 / -57.0 |

**The ripple of the +15 and -15 V rails** comes on top. Q2's stiff bias lets about twice as much of the -15 V rail through as before. With the amp idling the reservoirs carry 19.6 and 19.1 mV rms at 120 Hz. The regulators take off 57 dB (LM317) and 60 dB (LM337) by their sheets'
typical figures at 10 V out without a capacitor at ADJ, 3.5 dB less at 15 V out. Added in the worst phase, 120 Hz at Gain 10 / Master 10 goes from -100.6 to -83.9 dBV: 16 dB under the threshold, 22 dB under the hiss. No line counts at any of the five settings,
nor with 10 dB less rejection, where that line is 7 dB under the threshold and 13 dB under the hiss. This part is by calculation from the netlist's transfer; `supply_hum.py` doesn't do it yet.

The whole hiss, 20 Hz to 20 kHz, is -54.0 dBV (-56.2 dBV(A)) at the defaults and -28.4 dBV (-30.4 dBV(A)) at Gain 10 / Master 10.

- Loudness: 100 dB SPL at 1 W (2.83 V into 8 ohm) and 1 m, the same at every frequency. That is on the safe side: the sheet of the speaker modeled here (Jensen C12N, 8 ohm) says 97.7 dB, and Electro-Voice lists the EVM12L Classic at 100 dB.
- Threshold: ISO 226:2003, Table 1, T_f, the pure-tone threshold in a free field from ISO 389-7. The values were read from two published implementations that agree (`iso226.m` of the IoSR MatlabToolbox and crackedbassoon.com, "Equal-loudness contours"), not from the standard itself; between them, straight lines over the logarithm of frequency.
- This is the hum that comes through the supply. What the guitar's pickups, the wiring or the transformer's field add is not in it.

## Every op-amp's room (2026-12-25)
`opmargins.py`, the whole amp in ngspice on the solver's own time points, tree reverb@2e37307 (the audio circuit has not changed since). Volts left to the limits the makers guarantee, at the input and at the output, the least of each column's runs.
As recorded: the lead at Gain 10 and the rhythm part at Gain 5 / Reverb 10. 6 dB up: Gain, Treble, Bass, Master 10, Clip 0 and 10. 12 dB up: the same at Clip 0 with Reverb 10, four recordings. Under 1 V is bold.

| op-amp | type | played as recorded: input / output | 6 dB up, all at 10: input / output | 12 dB up, all at 10, Reverb 10: input / output |
|---|---|---|---|---|
| XBI | OPA1655 | 9.8 / 11.8 | 9.0 / 11.0 | 7.24 / 9.24 |
| XB1 | OPA1655 | 9.7 / 11.0 | 6.7 / 8.2 | 1.91 / 3.91 |
| XB2 | OPA2134 | 11.2 / 13.5 | 10.9 / 13.2 | 9.25 / 11.27 |
| XB2F | OPA1655 | 12.4 / 14.4 | 12.1 / 13.9 | 10.52 / 11.47 |
| XB3 | OPA2134 | 9.4 / 9.6 | 5.9 / 4.0 | **3.61 / 0.27** |
| XBG | OPA1642 | 8.2 / 9.9 | 4.6 / 4.3 | **0.86 / 0.56** |
| XS1A | OPA2134 | 8.5 / 10.6 | 8.2 / 9.8 | 7.51 / 9.43 |
| XS1S | OPA2134 | 8.2 / 10.6 | 7.8 / 7.1 | 7.13 / 9.42 |
| XS1B | OPA2134 | 8.3 / 10.6 | 7.1 / 9.4 | 7.48 / 9.78 |
| XS1M | OPA2134 | 8.6 / 10.6 | 7.9 / 9.8 | 7.84 / 9.81 |
| XBP | OPA2134 | 11.5 / 10.3 | 11.5 / 9.6 | 11.50 / 9.28 |
| XSH | OPA2134 | 11.5 / 9.9 | 11.5 / 9.5 | 11.31 / 9.37 |
| XFW1 | OPA2134 | 11.2 / 8.5 | 11.1 / 7.4 | 9.62 / 7.11 |
| XFW2 | OPA2134 | 11.3 / 10.8 | 11.3 / 6.5 | **10.14 / 0.00** |
| XEB | OPA2134 | 10.3 / 12.7 | 10.3 / 12.6 | 10.26 / 12.56 |
| XVC | OPA2134 | 10.3 / 13.2 | 10.3 / 13.2 | 10.26 / 13.21 |
| XRD | OPA2134 | 9.7 / 6.5 | 9.1 / 4.2 | 8.83 / 3.63 |
| XRR | OPA1655 | 12.7 / 12.2 | 12.8 / 14.8 | 12.71 / 2.94 |
| XMX | OPA2134 | 11.5 / 11.5 | 11.4 / 11.5 | 11.42 / 2.91 |
| XMK | OPA1655 | 12.2 / 13.6 | 10.4 / 10.3 | **1.87 / 0.22** |
| XPH | OPA1642 | 10.2 / 13.5 | 9.8 / 13.0 | 9.50 / 12.77 |
| XDPA | OPA4140 | 11.5 / 13.5 | 11.5 / 13.4 | 11.50 / 13.21 |
| XDPB | OPA4140 | 11.5 / 11.6 | 11.5 / 10.1 | 11.50 / 10.32 |
| XDPC | OPA4140 | 11.5 / 12.1 | 11.5 / 14.8 | 11.50 / 14.80 |
| XDPD (until 2026-12-27, a spare; now Q2's bias follower) | OPA4140 | 11.5 / 14.8 | 11.5 / 14.8 | 11.50 / 14.80 |

No op-amp goes past a limit. Three things come close, all 12 dB over the recordings with everything at 10:
- **XMK**, the make-up stage behind the Master, has 0.22 V left in one of the four (the rhythm part), at Reverb 10 only. The pairs after it limit from 0.5 V at their gate, long before.
- **XB3 and XBG**, the two op-amps before and after the Gain pot's second section, have 0.3 and 0.6 V left in one of the four.
- **XFW2**, Shade's rectifier, stands at its negative limit in one of the four. The envelope takes only its positive side (DENV blocks the other), so what Shade does and what is heard do not depend on it.

## The op-amps' own loops (2026-12-25)

`stageloop.py` breaks the loop of each op-amp in the built netlist, with the sheet's input capacitance and 5 pF of board at both inputs, 116 pF more at the two - inputs wired to Clip's switch (the wires' lengths: Clip) and 100 pF at every output, and reads it between the two
inputs, four ways, the lowest counts. The limit is 45 degrees. The op-amp's own curve is the card's (typical bandwidth, one second pole), not the maker's measured phase.

Eight stages were under it, because the resistance at one of their inputs and that input's capacitance make a pole near the crossing:

| stage | before | now | part |
|---|---|---|---|
| Shade's offset stage | 25.6 | 71.9 | 22 pF across its feedback resistor |
| behind the stagger | 26.8 | 72.9 | the same |
| Shade's summer | 29.3 | 78.4 | the same |
| infrasonic stage | 33.0 (31.2 with the OPA2140) | 58.1 | the same |
| makeup between the Masters | 35.7 | 55.9 | the same |
| Shade's first rectifier, a diode conducting | 40.5 | 65.9 | the same |
| Q2's gate follower | 40.3 | 51.2 | 10 pF from its + input to ground |
| input follower | 40.9 | 50.8 | 15 pF of the jack's 47 (48 now) moved behind the 390 ohm |

The mixer had 47.4 and has 82.0. A follower's + input counts too: a high resistance there and the capacitance between the two inputs feed the output back. 22 pF and the largest of these resistors, 22k, stand at 329 kHz.
The follower into Clip's pad drives a lead to the switch; how it stays above 45 degrees with that is told under Clip.
The parts change the response from jack to speaker by 0.04 dB at the most, the third octave at 20 kHz (twelve settings of the knobs, ngspice).

## What a loud note leaves behind (2026-12-23)
A loud passage shifts the charge on Q2's source capacitor and on the tails' capacitors, so the note after it starts a little off. `q2bias.py recover`
measures that (196 Hz, Gain 10, Clip 0: a note at -32 dBFS, 500 ms of it 24 dB louder, the note again): per 20.4 ms frame, how far the note is from its own settled self, harmonics 1 to 20 as complex amplitudes, all together, in dB under the note.

**The limit: 30 dB under the note in the first two frames (to 41 ms), 40 dB in the next three (to 102 ms), 50 dB after that.** Half a dB of level, about the smallest change heard,
is a residual of -24.5 dB, and the first 20 ms after a burst are masked by it.

**This limit was changed twice, and that is on record on purpose.**
1. First: the change against the old circuit's recovery had to stay 50 dB under the note. Dropped, because it counted every difference, a faster recovery included: with CS2B at 4.7 uF
   the amp settled sooner than the old one (-40.2 against -37.6 dB in the first frame) and failed. The amp has never been released, so the old circuit is no sound to preserve.
2. Then: no worse than the old circuit, frame by frame (+0.5 dB). Dropped, because both are far below hearing, and one frame was judged against a dip in the old curve.

The parts now chosen failed both of those. So the third limit was tried on two circuits known to be slow, to see that it can still fail one:

| all harmonics, dB under the note, frames 0 to 7 | 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 | verdict |
|---|---|---|---|---|---|---|---|---|---|
| the limit | 30 | 30 | 40 | 40 | 40 | 50 | 50 | 50 | |
| the circuit before | 37.6 | 46.1 | 50.2 | 56.6 | 65.3 | 74.3 | 69.2 | 67.0 | passes |
| chosen: 100 uF tails, CS2B 10 uF | 36.1 | 44.4 | 49.5 | 56.0 | 63.8 | 73.7 | 73.6 | 70.7 | passes, 6.1 dB to spare |
| tails with the first resistors and 47 uF | 35.1 | 42.0 | 46.6 | 50.8 | 53.8 | 55.6 | 56.7 | 57.6 | passes, 5.1 dB to spare |
| CS2B 47 uF | 32.1 | 36.4 | 39.3 | 42.2 | 45.0 | 47.7 | 50.3 | 52.9 | FAILS (two frames) |

**Which notes it is for.** The family's rule applies it to notes under 3 % distortion after a burst 12 dB louder. This note has 4.1 % by itself (H3 -27.7 dB) and its burst is 24 dB
louder, so the table is a harder test than the rule asks for, but not the rule's own. A clipped note is judged by its level: every third octave within 30 dB of the loudest within 1 dB of its
settled level from 60 ms after the burst and 0.5 dB from 150 ms, without overshoot. Read that way, the same runs give 0.02 dB and under 0.01 dB for the chosen parts, and CS2B at
47 uF would pass too (0.22 and 0.04 dB). `memory.py` holds the rule's own cases: a clipped note at 82 and 660 Hz, and a soft low E at Clip 10 with the circuit's linear ringing taken out.

**The clean-note limit is unproven on Rickhouse** (2026-12-24). At the rule's own terms no fault put in made it fail: a note at 196 Hz, Gain 10, Clip 0, -35 dBFS, 2.0 % distortion by itself,
after a burst 12 dB louder, leaves 10.4 dB of room with CS2B at 47 uF and the same 10.4 dB at 470 uF. So a pass on a clean note says that the leftover is small, not that the check would have
found one that is not. The table above, on the harder test, is the only evidence that the limit can fail.

It catches the grosser fault only. It answers whether a player could hear the leftover, not which circuit is best; the parts were chosen on the lowest figures, and the check prints every
frame so that a drop that still passes is seen.

## The pairs' tails are split (2026-12-23)
The driver pair's tail resistor went straight to the -15 V regulator, and what that rail carried reached the speaker with about 20 dB of gain. Hiss decks
with ideal rails do not show it. The LM337's sheet (TI SLVS047L, January 2015, section 7.5) gives 0.003 % of Vout rms of noise from 10 Hz to 10 kHz, at 25 C
with 1 uF at the output, and names no ADJ capacitor for that row: 0.45 mV at 15 V, about 4.5 uV per root Hz if flat.

| -15 V rail to the speaker, Gain 10, Master 10 | 60 Hz | 120 Hz | 240 Hz | 1 kHz | 5 kHz | 10 kHz |
|---|---|---|---|---|---|---|
| one tail resistor (before) | +17.1 dB | +20.6 | +17.1 | +19.3 | +21.0 | +21.4 |
| split, 10 uF to ground (first built; the parts below are 3 dB better at 120 Hz by calculation) | -8.4 dB | -10.8 | -20.4 | -30.7 | -43.0 | -44.1 |

At the speaker that is 1.4 dB of Gain 5 / Master 6's A-weighted noise: -51.3 dBV before, -52.7 dBV built, with the regulators' noise in the netlist as
parts. The rails' share fell from 27 % of the noise power to under 1 %. `noise.py` now also counts every op-amp's 1/f rise and supply rejection:

| setting | speaker, dBV(A) | with a noisy LM3886 (sheet maximum) |
|---|---|---|
| Gain 5 / Master 6 | -52.7 | -52.6 |
| Master 0 | -76.0 | -72.5 |
| Gain, Master, Treble, Bass 10 | -23.7 | -23.7 |
| Reverb 10 | -51.8 | -51.8 |

Both pairs have it: driver 36.8k + 562 ohm, Clip 55.2k + 787 ohm, 100 uF each (at first 33.2k + 4.22k and 49.9k + 6.04k with 10 uF). The small part is at the rail: the less
voltage across it, the less a loud note moves the capacitor ("What a loud note leaves behind"). The whole tail sets the current, 37.4k and 56.0k as before: 410 to 432 and 273 to 288 uA
over the J201 window's 0.3 to 1.15 V. The time constants are 55 and 78 ms, so 39 of them or more pass before the mute lets go at 3.1 s.
`q2bias.py rails` makes the table; `RH_TAIL=off` is the circuit before.

## The pairs: the circuit holds the speaker's DC, selection only the sound (2026-12-23)
Every ordered pairing of the accept window's corners, and one half 20 K warmer, 96 in all (`pairs.py`): the speaker's DC moves by 0.0000 mV. The Clip pair and
the driver are both capacitor-coupled to what follows, so no pairing can reach the speaker's DC.

What a poor pairing does change is the sound, up to one half being off (30 of the 96 leave it with under a tenth of the tail). So the parts list asks for halves
that are alike: Vp within 40 mV and beta within 10 % (it was 50 mV until 2026-12-25; with the measured J201 card that gave H2 -34.5 dB, over the limit of -35). At every corner of the window such a pair keeps its gain
within 0.35 dB, H2 at or under -35.9 dB with 0.1 V on the gate, and at least 0.41 of the tail in each half (`pairs.py`: PASS, 0 faults).

**What the builder reads is not quite what the parts are** ([`j201_bag.py`](verify/j201_bag.py): PASS). One count of a 2000-count meter (1 mV) and 1 C between the parts put the difference of two readings off by up to 15 mV in
Vp and 11 % in beta (95 % of the time by at most 6 mV and 4 %); the meter's scale and the jig's resistors are the same for both halves and nearly cancel. So the guide asks for readings within 30 mV and 6 %. Pairs picked that way are
truly within 39.6 mV; 99.4 % of them are within 10 % in beta, the worst at 15 %. The errors in Vp and beta pull against each other at the pair's working current, so even the worst pairs found stay at H2 -39.7 dB or better.

**How many to buy.** The amp needs two pairs and three single parts inside the accept window. No sheet says how a bag's parts are spread. Assumed: evenly over the sheet's whole range (Vp 0.30 to 1.50 V, IDSS 0.2 to 1.0 mA, beta
0.75 to 1.66 mA/V^2), or bell-shaped with those ends at two sigma. A bag of 30 is then enough 96 and 100 times in 100, one of 20 65 and 88 times. Parts from one batch are usually closer together than that.

## Shade reads its own output (2026-12-23; the review's ruling of 2026-12-15)
Shade is there to hold the 2-5 kHz band back as you play harder. Until now its side chain read Q1's follower, ahead of the Gain, and about 5 dB
of envelope swept the whole cut. So the band at the output fell as the input rose, and came back up within a note.

Three circuits were screened on twelve picks (soft, medium and hard; four pitches) at five levels, 0 to +12 dB, and Gain 1, 5 and 10. The
screen is a sample-by-sample model of the block on recorded drives; it gives the old circuit's SPICE figures (-1.4 dB per dB, 4.5 dB of swell).

| Side chain reads | least band slope, dB per dB | worst swell-back over Shade 0 | with Q5 across its window |
|---|---|---|---|
| Q1's follower (before) | -1.34 | 4.80 dB | -0.87 to -1.75 |
| Q2's gate, after the Gain, today's law | -0.85 | 3.23 dB | not run |
| the summer's output, after the cut (built) | 0.00 | 0.65 dB | 0.00 at every corner |

- A fixed full cut with no side chain at all reads 1.04 dB on the swell measure and -1.62 dB outside the band, so those figures are the
  band-pass's own skirts, not the side chain.
- Reading its own output, the side chain is a feedback loop: whatever gets through is what it measures, so the band can flatten and not fall.
  A feedback loop can also hunt. This one does not: see `shade_loop.py`.
- **The law** was then set on the four DIs at Gain 1 to 10, because the first version did almost nothing below Gain 5. The cut starts at a low level and takes
  10-14 dB of envelope to complete. In the design model, Shade 10, the 3.15 kHz third-octave, on the loudest tenth of 20 ms frames / on the soft ones
  (25-50 %), one figure per DI (puzzle lead, rhythm, chorus lead, Red Rocks):

  | Gain | hard picks, dB | soft picks, dB |
  |---|---|---|
  | 1 | -0.1 / 0.0 / 0.0 / -3.6 | 0.0 / 0.0 / 0.0 / 0.0 |
  | 3 | -7.0 / -3.5 / -5.6 / -7.6 | -3.1 / -0.4 / 0.0 / -3.3 |
  | 5 | -7.7 / -7.2 / -7.7 / -7.6 | -7.1 / -4.2 / -0.6 / -6.7 |

  At Gain 7 and 10 the clipper's output has nearly the same band level for soft and hard picks, so there Shade is close to a steady cut.
- **Rest trimmer:** the JFET has to rest just below its own pinch-off. With one fixed bias a |Vp| 0.35 part starts late and a 1.04 part cuts about 4 dB in
  silence. The 2k trimmer sets it from the Vp measured when the part was accepted: vc = 2 Vp - 0.1 V at the offset stage's output, no signal. The accept
  window uses 13 to 89 % of its travel. With an open wiper the JFET rests on: a steady cut, nothing harmed.
- **The pot** became 5k linear (2k with a loading resistor since 2026-12-24, below): each quarter then did 1.1 to 3.1 dB on hard picks from Gain 3 up. The 10k reverse-audio pot's third quarter did 0.8 dB.
- The rectifier's output is limited by a red LED and a 1N4148, so the envelope's ceiling is two parts and not an op-amp's rail.

**Even steps (2026-12-24).** With the 5k pot the last step of the knob was 3.3 to 5.3 times its smallest one. The cause is the 10.1k divider behind the wiper: it steepens the end of the
travel. A resistor from the wiper to the top of the same pot leaves 3.4 at best on the typical part (calculated). A 2k linear pot with 1.5k there changes only the travel in between; both ends
are as they were.

| JFET held on, Shade 0 to 10 | typical part | accept window's corners, pot at 0 and ±20 % |
|---|---|---|
| whole cut | 11.5 dB | 8.6 to 14.2 dB (rule: at least 5) |
| quarters | 3.0 / 2.2 / 2.3 / 4.1 dB | least 1.6 dB (at least 1), largest share 39 % (at most 60) |
| steps of 1, largest over smallest | 2.5 | 2.0 to 3.0 |

`shade_lock.py static`: PASS, 0 of 15 rows. This is the most the JFET can cut, not real playing; `shade_lock.py play` reads that. The pot is Alpha's RV16AF-41-17K-B2K: linear, 20 %, and
Alpha's 16 mm sheet lists 1k to 500k. The band-pass OPA2134 drives 857 ohm at Shade 0 (its sheet gives 0.00015 % distortion into 600 ohm, 0.00008 % into 2k); with the 1 uF film capacitor that is a corner at 186 Hz, far under
the band.

At Shade 0, Gain 10, the loudest second of Red Rocks at a 2 us step: R 1.000000 at the speaker against the 5k pot, the band-pass output swings the same ±4.3 V, and no third octave from
80 Hz to 16 kHz moves by more than 0.004 dB. The difference signal is 69.5 dB under the playing, 12 dB more than the solver's own (81.2 dB: the same circuit at another step). That part is
real and is not distortion: a pot does not end at zero. The model's 1 ohm of end resistance is a larger share of 857 ohm than of 5k, so a little of the band still reaches the JFET. Alpha's
sheet for the RV16AF gives no end resistance; its sheet for the dual part of the same 16 mm family (RV16A01F) allows 10 ohm for values up to 20k. That would take about 0.08 dB off the band
on the hardest picks at Shade 0 (calculated; 0.02 dB with the 5k pot). The condition set for this change was "no worse than now by more than solver noise". It is **not strictly met**, and
accepted: the part changes a load on purpose, and what is left is 69.5 dB under the playing.

**On the four DIs, whole amp (2026-12-25).** `di_frames.py`, the loudest second of each, Sag 0, clean tree 2e37307. The 3.15 kHz third-octave at the speaker against Shade 0, on hard / soft picks, dB:

| | puzzle lead | rhythm | chorus lead | Red Rocks |
|---|---|---|---|---|
| Shade 2.5, Gain 5 | -2.6 / -2.0 | -2.5 / -2.3 | -2.7 / -2.6 | -2.4 / -2.4 |
| Shade 5, Gain 5 | -4.4 / -3.4 | -4.3 / -3.8 | -4.6 / -4.5 | -4.2 / -4.0 |
| Shade 7.5, Gain 5 | -6.2 / -4.5 | -6.0 / -5.2 | -6.6 / -6.3 | -6.1 / -5.5 |
| Shade 10, Gain 5 | -9.0 / -6.2 | -8.7 / -7.5 | -9.7 / -9.3 | -9.2 / -7.8 |
| the same, Shade's JFET (Q5) at Vp -1.04 V, the accept window's high end | -7.5 / -5.0 | -6.9 / -5.9 | -7.9 / -7.5 | -7.4 / -6.3 |
| the same, at the window's low end | -9.1 / -7.1 | -9.7 / -8.6 | -9.9 / -10.1 | -9.6 / -8.7 |
| Shade 10, Gain 10 | -6.4 / -5.9 | -7.4 / -7.2 | -7.8 / -6.7 | -9.1 / -7.8 |

On hard picks every quarter of the knob does 1.7 to 3.1 dB, and none does more than 34 % of the whole.

[`shade_loop.py`](verify/shade_loop.py) runs the block's own netlist lines in ngspice: a slow ramp from 30 mV to 6 V and back at 3.16 kHz, then a
burst. `RH_SHADE=old` is the circuit before.

**How far Shade dips after a pick, and why the timing stays (2026-12-25, in the engine; the circuit is unchanged).** The envelope pulls the band down in
about 12 ms and lets go over some 200 ms, so the gain lies for a moment under a straight line from the attack to the sustain. To measure that movement alone, each pick was
rendered with Shade's control held at nine fixed voltages, and the level (averaged over 36 ms, so over whole periods) was read at the control's own voltage for every millisecond.
Shade 10, the most the gain lies under the line from 4 ms after the pick to the sustain:

| Gain | whole level, five held picks | whole level, Red Rocks riff | 2-5 kHz band alone, held picks | 2-5 kHz band alone, riff |
|---|---|---|---|---|
| 1 | 0.9 to 1.4 dB | 1.2 dB | 1.0 to 1.5 dB | 2.4 dB |
| 3.5 (Clip 10, Sag 10) | 0.3 to 0.8 dB | 0.5 dB | 0.5 to 0.9 dB | 1.5 dB |

- (Whole level at the Mic output, the band at the speaker.) The larger figure in the band is Shade's purpose: it pulls a hard pick down there and lets go again. In the whole sound it comes to 1.2 dB, under the 2 dB limit.
- The riff depends on where the pick is taken to start: 1 ms earlier it reads 1.9 dB at Gain 1 (3.5 in the band).
- A slower release makes the dip deeper, not shallower (30 to 250 ms tried): the gain is still falling 12 to 20 ms after the pick, and a slow release then holds it there.
- A faster envelope (0.47 or 0.56 uF for CENV) makes the dip smaller but follows the wave: on a held chord with a string's overtones it adds 4 to 5 dB of
  intermodulation at Gain 1, against 2.4 dB with 1 uF. So 1 uF, 2.2k and 30.1k stay.

## B3: the stagger's tap, so its input stays in range (2026-12-15)

**What was wrong.** B3, the buffer between the stagger attenuator and the Clip stage, followed Q2's drain through CST. At the hot
corner its input reached -14.5, -15.6 and -16.2 V on the hard chord at +12, +18 and +24 dB over the labels' level. The OPA2134
guarantees its input to -12.5 V on ±15 V, so the input was out of range at every one of those levels. At +18 and +24 dB it went past
the rail, where the input diodes conduct (through the 1k).

**What it did** (work/inblock/b3demo.py on cmrange's stimulus, with the op-amp model that holds the input range and the diodes;
b3demo.log):
- CST's charge after each segment is the same with and without the fix, to within 0.1 mV. The diode current stored nothing.
- At the speaker, old minus new, in 10 ms windows after each onset: at most 0.75 dB in the first 80 ms, 0.00 dB from 150 ms on.
- So it was not a stored-charge fault like Q2's. It was an input beyond its range, with a transient under a decibel. It is fixed
  because an input beyond its range is wrong in itself.

**The fix.** The stagger's bottom resistor is split. cpi taps the same 48k at 29.4 / 48.1 = 0.611 (Rt 18.7k, Rb 29.4k), and B3 makes it up
as a non-inverting stage (Rf 6.04k, Rg 10.0k: x 1.604; since 2026-12-27 4.64k, x 1.464, for Q2's higher gain).
- cp / sta is 0.9804 against 0.9792 before (+0.011 dB). The corner moves 0.1 %. AC: +0.02 to +0.03 dB.
- B3's input now peaks at -9.1, -9.8 and -10.4 V at +12, +18 and +24 dB, inside its range.
- The clip point, referred to the stagger node, is unchanged at about 14.8 V. B3 still clips at its output swing, as when the Clip
  stage was fitted.
- With the final circuit (this fix, B1 on the OPA1655, the new op-amp model) against F as accepted (untapped B3, OPA2134 B1, the old
  model), on cand.py's screen (b3cmp.log):
  - hot corner, natural and +12 dB: level 0.00 dB on every pick, R at least 0.99998, the difference -43 to -57 dB, H2 and H3 the
    same to 0.1 dB;
  - Gain 5 / Master 6: level +0.01 to +0.02 dB, R 1.00000, the difference -52 to -60 dB, H2 and H3 the same.
- Hiss, dB(A), against the untapped B3 (b3noise.log): +0.06 at Gain 5 / Master 6, +0.07 at Gain 3 / Master 10, +0.02 at Gain 10 /
  Master 1, +0.03 at the hot corner, +0.04 at Reverb 10.

## Film capacitors' leakage (2026-12-15)

The bound for a film capacitor's leakage is set by its data sheet. Take the guaranteed insulation-resistance minimum at 25 °C, multiply by
the guaranteed fraction left after endurance (0.5), then by the dielectric's guaranteed factor from 25 to 85 °C. That factor is 1/25 for PET
and 1/20 for metallized PP (Dearborn). The 25 °C minima are: PET, 15,000 MΩ up to 0.33 µF, 5,000 MΩ·µF to 1 µF and 1,000 MΩ·µF above;
PP (WIMA MKP 4), 100 GΩ up to 0.33 µF and 30,000 MΩ·µF above.

The limits are 3 mV on any pot, switch deck or the jack at rest. The speaker's share goes into the standing-DC figure. To check this, the
operating point was run with a resistor equal to each capacitor's end-of-life IR across it, at Gain 5 / Master 6 with the guitar on the pickup
model (work/inblock/leak.py).

| cap | DC across it | PET at the bound | PP |
|---|---|---|---|
| CC1 (jack, 100 nF) | 2.18 V | 7.3 nA: 0.84 mV on the player's own pots (worst case: a 500k volume at mid, 115k at the jack) | 0.10 mV |
| CB1 (1 µF, Q1's drain to B1) | 10.42 V | 103 mV on b1; 0.00 mV on every pot | 14 mV on b1 |
| CST (15 nF) | 13.11 V (11.3 since 2026-12-27) | 2.06 mV on Clip deck A | 0.25 mV |
| CJO (1 µF, the pair's drain to its divider; now 220 nF PP, below) | 15.59 V | 28.9 mV on decks B-D | 3.87 mV (220 nF: 1.16 mV) |
| CO4 (0.47 µF) | 20.62 V | 2.06 mV at the speaker | 0.27 mV |
| every other film | no standing DC | | |

- **CB1** stays as it is. b1 reaches the tone stack only through capacitors (330 pF C0G, 680 nF and 68 nF film) and the Shade side chain
  only through 10 nF, so its 103 mV reaches no pot. That 103 mV is counted against B1's input range in the op-amp table.
- **CJO** (the pair's drain to its divider, 15.6 V across it) fails at 1 µF even as PP: 3.87 mV on decks B-D. A block and bleed at the
  share stage's input (1 µF PP in series, 330k to ground, the divider's bottom raised to 432k) fixed the leakage, but it held the decks
  at -134 mV at the un-mute (CJO charging into 652k), and a Clip step there was only 1.5 dB under the power-event bar (work/inblock/
  pc_clipstep.py: Clip 0 to 4 in steps at 3.14, 4, 5 and 6 s on the real supply harness). The cure is a smaller CJO in polypropylene, with
  no block and no bleed: at 0.33 µF or less PP's bound is 2.5 GΩ, so 6.2 nA, 1.16 mV on decks B-D and 2.09 mV with S1A's guaranteed 5 nA
  input bias (the divider back to 220k / 220k with RS1K 1.21M).

| CJO | corner | at 82 Hz / 20 Hz / 5 Hz re 1 µF | decks at the un-mute | Clip-step clicks re the bar (3.14 / 4 / 5 / 6 s) | mid-note dip, G10/M1 +12 |
|---|---|---|---|---|---|
| 1 µF + block, bleed | - | - | -159 mV | -1.5 / -3.7 / -11.4 / -18.0 dB | 0.00 dB |
| 100 nF PP | 3.6 Hz | -0.016 / -0.14 / -1.7 dB | -2.8 mV | -46.0 / -59.9 / -51.8 / -53.7 dB | 0.27 dB |
| **220 nF PP** | 1.6 Hz | -0.009 / -0.03 / -0.38 dB | -6.7 mV | -31.9 / -36.6 / -47.9 / -59.3 dB | 0.01 dB |

  Both parts are within every limit (the mid-note dip's is 1.15 dB, below). 220 nF is the part because it leaves the one shape the player
  objects to, a level that dips and swells back while a note rings, at 0.01 dB where 100 nF leaves 0.27, at no cost in leakage or
  response; its clicks are 32 dB or more under the bar, where 100 nF's 46 dB makes no audible difference.
  - Elsewhere the two match the block: hot corner, natural and +12, level within 0.01 dB and time picture within 0.02 dB per pick; the
    subsonic rows within 0.5 V (hot thump below 30 Hz 11.4 V for 220 nF against 11.5 V); Q2's recovery identical.
  - **Since 2026-12-25 it is 100 nF,** into 301k / 100k (4 Hz): the stage then settles sooner after a loud chord, and the dip of 0.27 dB is within the limit.
- **CC1, CST and CO4** are polypropylene, at the same values (and CJO, at 100 nF). The rule for this amp: a film capacitor that holds standing DC and has a pot,
  a switch deck, the jack or the speaker on its other side is polypropylene.
  - With them, the films' worst case is 0.25 mV on deck A and 0.27 mV at the speaker.

## Op-amp model: input range, input diodes, load-dependent swing, current limit (2026-12-15)

The op-amp macro is OPAMPX, in spice/models.lib. It holds four things the parts' sheets guarantee and the old macro did not:

- **Input common-mode range.** Past the range, the output is driven to that side's rail. This is what TI's phase-reversal-protected
  parts do.
- **Input steering diodes** to each supply pin.
- **Output swing that depends on the load**, fitted to the sheet's guaranteed points:
  - OPA2134: 10k and 2k.
  - OPA1655: its one 2k point, held at every load.
- **Output current limit at the sheet's short-circuit current:**
  - OPA2134 / OPA1642: +36 / -30 mA.
  - OPA1655: ±100 mA.

The current limit and the range term are gated on the supplies being up. The current limit is also off at time 0, because there it gave
ngspice false operating points (work/inblock/opcur.py shows every output well inside its limit at rest).

Three earlier forms of the swing and the current limit stalled ngspice in the full amp:
- a series drop controlled by its own current;
- a tanh-limited output current;
- an output clamp to out ± ro × the limit.

The LM3886 keeps the plain macro.

**The output limits may not cross** (found 2026-12-15 by a power-on run that stalled at 25.7 ms, B3, rails at ±0.18 V). Each output
limit was the supply minus its dropout, so while the supplies spanned less than the two dropouts together (1.7 V for the OPA2134, 4.1 V
for the LM3886) the top limit sat below the bottom one. Between them the output fell as the input rose, the loop turned regenerative
and ngspice's timestep collapsed. It happens at every switch-on and switch-off; earlier power runs got through by luck. Each limit is now
held on its own side of mid-supply by a smooth max / min (20 mV), in OPAMPX, the plain macro and power_cycle.py's LM3886P; with the
supplies down the output sits at mid-supply. In normal operation the guard is exactly inactive (a follower's DC transfer is identical to
every printed digit). models_check.py sweeps each macro's supplies from 0 to full span and asserts the output is monotone in the input at
every span: the old form fails it for every part, the new one passes.

## The LM3886 is a declared clipper: the power section's breakup (2026-12-15, the design review's ruling)

The family's rule: every op-amp and chip either is a declared clipper, with its evidence, or never clips on the playing set. In
Rickhouse the LM3886 at its rails is the power section's breakup, by design. UH-20's stricter rule (the chip never clips) does not apply
here: in UH-20 a JFET pair is the designed power clipper and the chip is only a gain block.

The evidence:

- **Sag no longer goes through the chip's rails** (2026-12-24): it lowers the ceiling of the driver pair ahead of the chip ("Sag", below). At high settings the pair clips first and the chip reaches its rails
  less. The figures given here before (rail droop at Gain 6 / Master 8, no change of loudness) were of the rheostat, which measured nothing there.
- **A clean power amp was measured and rejected in the Clip design study** (the Clip design study's notes, "Clean power amp with a fixed T1 pickoff").
  - At P10 -20, 18 contexts scored 10 pass, 3 miss (t up to 1.09) and 5 inert: about 12 misses at the 73-context scale.
  - Clip-0 distortion at Master 6 or more fell by a median 6.6 dB (up to 31 dB), so the power section's breakup was gone.
  - The Clip law itself relies on the chip: at high Master the power amp's compression hides the loudness shift with pad depth, which
    is why the legal pad depth tracks Master.
- **What bounds the chip's clipping** (README, Verification):
  - the post-note check at the hot corner, -57.0 / -43.9 dB re the playing (note / chord) against a -30 dB limit;
  - the loop's phase margin, 70° at Master 10 / Sag 10;
  - no chatter at the DC detector with the low E and E chord at all-10 + Sag 10;
  - Headroom: "The LM3886 clips at its rails there, as it should" (Gain / Treble / Bass / Master 10, the puzzle DI +6 dB).
- **The surrogate models the clipping**: supply.clip, the sagging rails less the dropout, with the feedback network's state carried
  through each clip (-49 dB against ngspice).

**The stated cost of the infrasonic stage (below), on the declared clipper.** The stage is the coupling into the power stage. It tilts
Q4's flat tops, so the chip reaches its rails a little sooner. The figures come from the surrogate on the staged netlist
(work/inblock/stagefx.py, withdrawn 2026-12-24 with its engine; `onset.py` is the check now). The surrogate's d4b → po
section is the netlist's own AC transfer, so the stage sits ahead of supply.clip as it does in the circuit. Line output; the playing
set is the five picks plus a held low E and a held low A power chord, at natural level; Gain 5 / Master 6 otherwise.

Where power breakup begins along Master (the lowest Master at which the chip touches its limit anywhere in the playing set, by
bisection to 0.05):

| | Gain 6 | Gain 8 | Gain 10 |
|---|---|---|---|
| without the stage (CO4 470 nF into RIN4 22k) | 6.21 | 5.59 | 4.88 |
| **the 30 Hz stage** | **6.02** | **5.39** | **4.57** |
| 25 Hz | 6.05 | 5.39 | 4.61 |
| 20 Hz | 6.09 | 5.43 | 4.65 |

- At 30 Hz the onset moves earlier by 0.65 / 0.66 / 1.11 dB of Master (Master runs 3.3-3.6 dB per unit there).
- The time at the limit rises by a fifth to a half at Master 8-10. For example, at G10 M10 it goes from 5.50 to 6.71 % of samples;
  at G8 M10 from 3.48 to 4.57 %; at G6 M10 from 1.67 to 2.47 %. It stays 0 at G6 M6 and G8 M6.
- Every audible measure stays inside its threshold, Gain 6 / 8 / 10 × Master 6 / 8 / 10:
  - loudness within 0.03 LU;
  - pdl within 0.02 dB;
  - squash (the held chord's first 30 ms over 100-400 ms) within 0.02 dB;
  - sustain within 0.01 dB/s;
  - voice R against the stage-less circuit at worst 0.9990 (playing set) / 0.9975 (held chord), against the suite's audible 0.985.
- Sag keeps its action: the drop from Sag 0 to 10 on the held low E is 0.05 LU larger, and R of Sag 10 against Sag 0 moves slightly
  toward more audible.
- A lower corner buys almost none of the onset back. 20 Hz recovers 0.07-0.08 of a unit and about 0.6 percentage points of time at
  the limit, while failing the infrasonic bar (2.63 V against 2.25 V with the ideal filter). Most of the shift comes from the second-order
  section's phase near 40-100 Hz, whatever the corner. Ruled: 30 Hz.

## The infrasonic stage ahead of the power amp (2026-12-15; ruled 2026-12-16)

**New values since 2026-12-27: a soft note right after a loud one.** When a loud low note stops, the capacitors on its way go back to rest, and that slow wave moves the last J201 pair under the next note. It came mostly from the 10 uF at Q2's source. Six parts changed; what follows below is the stage as it was first built.

| part | before | now |
|---|---|---|
| CS2B, Q2's source bypass | 10 uF bipolar | 3.9 uF polyester film, 63 V |
| CO4 | 270 nF | 330 nF |
| CPH2 | 470 nF | 820 nF |
| RPH1 | 7.68k | 3.09k |
| RIN4 | 22k | 22.1k |
| RPHF | 1k | 604 ohm |

- **This change is meant to take something away, and only under the guitar.** Third octaves against the circuit before: 63 Hz +0.001 dB, 50 Hz -0.04, 40 Hz -0.23, 31.5 Hz -0.84, 25 Hz -1.9, 20 Hz -3.2; from 80 Hz up within 0.01 dB. Low E is 82 Hz, D 73, C 65: they keep their level. Below about 50 Hz a tuning does lose some.
  The small bypass takes level near 40 Hz, and the stage, now at 37 Hz with a Q of 1.2, gives most of it back.
- **The soft note itself,** in the whole amp in ngspice: 220 Hz at -50 dBFS right after half a second of 55 Hz at full scale (1.6 V peak at the jack), stopped at its worst phase; Gain, Master, Treble and Bass 10, Clip and Sag 0. Against the same note before the tone: -0.10 dB at 50 ms, 0.00 at 100, +0.01 at 200, 0.00 at 500; with the parts before: -7.01, -0.14, 0.00, 0.00. The limit is 1 dB from 50 ms and 0.5 dB from 200 ms.
- **The tone's own tail,** in the same runs, at the speaker 50 to 70 ms after the stop: 1.5 V instead of 4.8.
- **Below 20 Hz at the speaker,** five picks 12 dB up with everything at 10: 0.84-1.66 V, 1.24-1.54 before; the limit is 2.25.
- **The op-amp:** its output swings -1.65 to +1.85 V on rails of 15 and gives 0.08 mA at most. Its loop has 64.1 degrees.

**Why.** Hard playing at the hot corner rectifies in the clipping stages, and the even-order product lands below 20 Hz. Q4's
coupling (CO4 470 nF into RIN4 22k, a first-order 15 Hz corner) passed it to the LM3886. The result was about 3.7-5.1 V per pick
below 20 Hz at the speaker at hot +12 (cjo_cmp2.log, CJO 220 nF), against the family's 2.25 V bar. A larger or smaller coupling
cap does not fix it, because the content is generated inside the band the coupling must pass.

**What.** A unity-gain Sallen-Key high-pass on an OPA2140 half (an OPA1642's until 2026-12-26), between Q4's drain and RPAI. It is second-order Butterworth,
called 30 Hz:
- CO4 becomes its first capacitor (C1, 270 nF PP).
- CPH2, 470 nF PP, is its second.
- RIN4 stays 22k to ground (R2), so Q4's load is unchanged.
- RPH1, 7.68k, returns to the op-amp's output (R1).
- The op-amp's output drives RPAI.

RPAI goes from 1k to 20k, with CPAI 68 pF C0G:
- The input filter's corner stays at about 117 kHz, where RIN4's source impedance used to put it.
- The DC resistance at the chip's + input again matches its 20k feedback resistor. With 1k from the op-amp's output, the LM3886's
  bias current would have doubled the worst-case speaker DC (about 35 mV against 17.5 mV).

**Response against the stage-less circuit** (pahp_ac_hf.log):

| 20 Hz | 40 Hz | 82 Hz | 120 Hz | to 20 kHz | 100 kHz |
|---|---|---|---|---|---|
| -6.58 dB | -0.87 dB | +0.003 dB | +0.020 dB | within 0.003 dB | 0.046 dB |

With RPAI 1k the top end would have risen by +0.12 dB at 20 kHz and +2.3 dB at 100 kHz.

**The screens it had to hold** (all on the staged circuit). The infrasonic, time-picture, audit and leakage runs came before RPAI
went to 20k. RPAI and CPAI act only above 100 kHz and at DC (the offset, counted in the worst case below), and the op-amp's load
only got lighter, so they stand.
- **Infrasonic at hot +12 (total per pick, below 20 Hz at the speaker):**
  - nominal: 1.30 / 1.54 / 1.47 / 1.24 / 1.35 V, PASS, margin 3.3 dB;
  - tolerance corner (C +5 %, R +1 %, corner 28.3 Hz): 1.44 / 1.70 / 1.63 / 1.36 / 1.51 V, PASS, margin 2.4 dB.
- **The time picture's mid-note dip** (tpic.py, limit 1.15 dB): hot corner 0.14 dB, G10/M1 0.01 dB, both inside the captures'
  envelope.
- **Op-amp audit** (oprange_sk.log, hot and hot with effects): the new op-amp is clean everywhere, with input common-mode margin
  of at least 9.06 V and swing margin of at least 12.36 V.
- **Hiss at the speaker against the stage-less circuit:** +0.00 dB(A) at Gain 5 / Master 6, at G10 M10 and at the hot corner (with
  RPAI 1k it was +0.02-0.03; the OPA1655 measures the same as the OPA1642).
- **Leakage** (jack_leak_pp_sk.log):
  - CO4 holds 20.62 V and leaks 8.2 nA, giving +0.00 mV at the speaker;
  - CPH2 carries no DC.
- **Speaker DC worst case** (data-sheet maxima): about 17.5 mV, as before the stage.

**Its cost on the declared clipper** is the table in the LM3886 section above:
- breakup begins 0.2-0.3 of a Master unit earlier;
- time at the limit rises by a fifth to a half at Master 8-10;
- every audible measure stays inside its threshold.

SPICE agrees on the change in time at the limit (powerclip.py, the real transformer at 90 % mains, the five picks plus a held low E
and a held low A chord). At the hot corner, +12 dB, the share of samples at the chip's limit changes as follows, without the stage
→ with it:

| | E4 medium | A2 hard | D3 hard | E4 hard | E5 chord | held low E | held low A chord |
|---|---|---|---|---|---|---|---|
| SPICE (%) | 10.85 → 11.75 | 17.60 → 17.46 | 12.54 → 12.90 | 13.75 → 14.19 | 20.31 → 20.27 | 17.37 → 18.35 | 19.58 → 20.22 |
| change, SPICE / surrogate (points) | +0.90 / +0.98 | -0.14 / -0.36 | +0.36 / +0.41 | +0.44 / +0.62 | -0.04 / +0.45 | +0.98 / +1.25 | +0.64 / +0.89 |
| SPICE at the natural level (%) | 8.69 → 9.72 | 15.38 → 15.45 | 10.69 → 11.75 | 12.58 → 12.94 | 16.91 → 18.59 | 15.75 → 17.38 | 17.18 → 18.67 |

At the natural level (powerclip_report.log, 2026-12-16) the stage adds 0.07-1.68 points, the same order as at +12; real against open
rails at the speaker moves from -22.5 to -25.6 dB rms to -21.5 to -24.2 dB. At G10/M1, natural and +12, no sample reaches the limit on
either circuit.

- The surrogate (pclip_sur.py) reads 0.4-1.3 points below SPICE on the level itself. Its change agrees with SPICE's to within
  0.5 points.
- At hot +12, the real rails against open rails at the speaker move from -20.2 to -22.8 dB rms without the stage to -19.7 to
  -21.7 dB with it.
- At G10/M1 the surrogate puts the chip at its limit on no sample, natural or +12, with or without the stage. SPICE agrees at +12
  dB: no sample at the limit on either circuit. The open-rail demand there is 1.7-2.1 V against a 21.7 V limit (1.8-2.1 V with the
  stage), and real against open rails is -59 to -61 dB rms (the supply's ripple and impedance, not clipping).

## The LM3886's noise gain against the load (2026-12-16, the family check from UH-20)

**The sheet.** TI SNAS091C, p. 21, "Layout, Ground Loops and Stability": the LM3886 "is designed to be stable when operated at a
closed-loop gain of 10 or greater". Its gain-bandwidth product is bounded only as 2 MHz minimum (p. 23, eq. 14); the macro's 8 MHz is
the typical figure.

**The network.** RPF 20k from the output to the inverting input, then RPG 1k and CPG, 50 uF, to the top of the 0.22 ohm sense
resistor in the speaker's return. So the feedback fraction is 1/21 plus the load current's share through the sense resistor. There is
no capacitor across RPF and nothing from the inverting input to ground, and Master sits ahead of the stage. The noise gain therefore
depends only on the load.

**CPG is two 100 uF / 50 V low-leakage electrolytics in series, back to back** (50 uF). It was one 100 uF without a type, and a hot one leaks: the offset trimmed at build came back by 4.9 to 6.9 mV at the speaker at 70 C, of the 3.1 that may stand there.

- **Hot offset now:** 0.49 mV, with one of the two at its sheet's bound (0.002 CV at 20 C, times 3.5 at 70 C); the other lies the wrong way round and isn't counted.
- **Response** against 100 uF: -0.03 dB at 82 Hz, -0.04 dB at 41 Hz. What a loud note leaves behind it is the same.
- **Settling** to 1 mV after power-on: 0.4 s (0.8 with 100 uF), long before the amp un-mutes.
- **Voltage across the pair:** 0.06 V each way at 41 Hz and 17.5 V peak at the speaker, under 1 mV at power-on and power-off (without offsets). With the chip stuck at a rail it charges to the whole rail, 36 V in 6 s, either way round: so 50 V parts, and a single one would have stood in reverse.

**The figures without an output network** (work/inblock/noisegain.py and outlr.py; Middlebrook injection at the inverting input;
noise gain = V(po) / V(pn); the window runs from where the loop gain is +20 dB to ten times crossover; the rows with the coil are in
the next section):
- **Its own speaker:** 20.5-21 from 20 kHz up, identical at Master 0 / 5 / 10, Sag 10 and the hot corner. At the 2 MHz chip the
  least is 19.85. In band the least is 12.4, at 20 Hz.
- **Speaker switch open:** 21.0.
- **Clipped and recovering:** the loop is open while clipped and closes back into the same passive network. The sheet gives no
  overload-recovery figure (a first-build measurement).
- **Resistive loads:** 8 ohm 13.68; 4 ohm 10.28 (10.14 at worst 1 % tolerance of Rf, Rg and Rsense, 9.95 with a 5 % sense resistor,
  so Rsense is 1 %); 2 ohm 7.04; a short 1.0.
- **Cable capacitance across the load:** at 10 nF it holds (8 ohm + 10 nF: 10.18 at 8 MHz). At 100 nF it falls to 1.4-7.2 at MHz,
  because the cable's current returns through the sense resistor.

So without an output network the amp would have needed an 8 ohm minimum load and short cables. The design review ruled the coil in
(2026-12-16); with it every load from a short to 100 nF of cable holds 10 or more at both chip bandwidths.

## The output network: 30 uH || 10 ohm, and its correction ahead of the chip (2026-12-16, the design review's rulings R5-R7)

**What.** The sheet's own output network, an air-cored coil with a 10 ohm resistor across it, between the speaker switch and the
speaker jack (after the voltage feedback's take-off). The Zobel (10 ohm + 470 nF) stays at the chip's pin, ahead of the coil. The speaker's return keeps the 0.22 ohm sense
resistor, now 1 %.
- Coil: **Jantzen 000-0060**, 0.030 mH, 1.60 mm (14 AWG) wire, 0.040 ohm, air core, outer diameter 30 mm, 25 mm high, 87 g (Jantzen's
  "Air Core Wire Coil" product list, row 000-0060: +-1 %, 0.040 ohm). Distributor listings of Jantzen's coils (Parts Express) give
  +-3 %; Jantzen's own pages give no figure beyond the list. Sized on the worse: 29.1-30.9 uH.
  - First sized as 000-0171 (0.033 mH, 18 AWG, 0.070 ohm, 23 g, 8 mm high). Re-rated after the hot-to-chassis case (below): with the
    chip cycling on its thermal limit into a short that bypasses the sense resistor, that coil can take about 2.9 W. That is more
    than the small 18 AWG winding should carry (class 155 enamel). The 14 AWG coil takes 1.7 W at most, in four times the mass. It
    also loses less (0.03 dB flat instead of 0.05), and the shelf was refit for it.
- **The substitution window, in the model's terms:** any air-cored coil of **29-33 uH with DC resistance 0.035-0.050 ohm, wire
  1.4 mm (15 AWG) or heavier** (an iron or ferrite core is out: it saturates at the chip's current limit). The checks:
  - at 29 uH the short row's least noise gain is 10.50 (2 MHz, outlr_size60.log);
  - across the window, with the shelf's tolerance corners and both chip bandwidths, the response into the speaker moves at most
    0.083 dB against today (outwin60b.log);
  - 36 uH would move it 0.109 dB, so the window stops at 33;
  - the heat in the hot-to-chassis case is 1.7 W at 0.040 ohm and 2.1 W at 0.050 ohm (the bound below).
- The resistor across it: **10 ohm, 5 W** (wirewound or metal film).
  - Into the speaker (rout.py, recorded hot +12 playing at 90 % mains, the chip's 11.5 A limit): 0.012 W mean, 0.023 W worst 1 s.
  - Into a short at the jack before the detector trips (the chip current-limited): 0.75 W mean, 1.53 W worst 1 s, 2.72 W worst
    10 ms, 20 W peak. At 132 V mains that worst second scales to about 2.3 W, so 5 W keeps a 2x margin.
  - In the hot-to-chassis case (below), on recorded hot playing: at most 1.9 W under the thermal bound.
  - The Zobel's resistor: 0.32 W mean, 0.67 W worst 1 s into the speaker (rated 3 W).

**Why this value.** It holds every row at or above 10 at 2 MHz, the sheet's minimum gain-bandwidth, at -3 % (outlr_size60.log).
Nominal rows (outlr_final.log; least noise gain, 8 MHz / 2 MHz):

| load | speaker | open | short | 2 ohm | 4 ohm | 8 ohm | 8 ohm + 1 nF | 8 ohm + 10 nF | 8 ohm + 100 nF | speaker + 100 nF |
|---|---|---|---|---|---|---|---|---|---|---|
| nominal | 20.82 / 19.89 | 21.00 / 21.00 | 14.00 / 10.65 | 14.55 / 11.11 | 15.09 / 12.21 | 16.08 / 14.30 | 16.08 / 14.30 | 15.51 / 14.28 | 14.69 / 14.17 | 14.68 / 14.70 |

At -3 %: short 10.50, 2 ohm 10.99 (2 MHz).

**Phase margin on the sheet's own open-loop curve** (the design review, from Hanwell; fig49loop.py, fig49loop.log). TI's PSpice
macro does not reproduce SNAS091C Figure 49 (180 degrees near 2.8 MHz). Hanwell's fit to the figure was used instead (lmac.lib:
the dominant pole at GBW 2 or 8 MHz, two poles at 3.3 MHz and one at 21 MHz), with the loop broken inside the chip, so the current
feedback through the sense resistor is in the loop.
- Every row (speaker, open, 0 / 2 / 4 / 8 ohm, the cable rows; both bandwidths; the excess poles as fitted and a third lower) has a
  single crossover.
- The least margin is **60.8 degrees** (2026-12-24, 120 rows, the chip's output resistance at 0.2, 1 and 3 ohm, for the sheet gives none; 60.5 before): 8 MHz, poles a third lower, 0.2 ohm, a short at the jack. At 2 MHz every row is 75 degrees or more.
- Required 45: met on every row.

**What the coil costs, and the correction.** Into the speaker the coil and its DC resistance alone would move the response by -0.08 dB at
1 kHz and -0.30 dB at 10 kHz (outlr_fit60.log): the coil's reactance against the speaker's impedance, plus about 0.03 dB of flat loss
from its 0.040 ohm. The rising part is corrected ahead of the chip: the infrasonic stage's OPA2140 half becomes a shelving
non-inverting stage, **RPHF 1k from its output to its inverting input, RPHG 51.1k + CPHG 1.2 nF C0G from there to ground** (+0.17 dB
above its 2.6 kHz corner; the best of a 1k / 47-75k x 1.0-2.2 nF grid, outlr_fitsk60.log). It is the only place ahead of the chip a
2 R + 1 C network can do it: an R-C network cannot raise an impedance with frequency, and across RPG it would move the noise gain. The
flat 0.03 dB is accepted as it is (the design review, 2026-12-16).

Against today (outvoice.log; change in dB at the jack, pickup EMF in; the first coil's table is in outvoice_c0171.log):

| into | 62 Hz | 125 | 250 | 500 | 1k | 2k | 4k | 8k | 10 kHz | worst, 62 Hz-10 kHz |
|---|---|---|---|---|---|---|---|---|---|---|
| its own speaker (8 MHz) | -0.029 | -0.003 | -0.026 | -0.037 | -0.043 | -0.003 | +0.042 | +0.004 | -0.036 | 0.043 |
| its own speaker (2 MHz) | -0.029 | -0.003 | -0.026 | -0.037 | -0.043 | -0.003 | +0.042 | +0.004 | -0.038 | 0.043 |
| 8 ohm (information) | -0.026 | -0.025 | -0.023 | -0.016 | +0.006 | +0.072 | +0.122 | +0.043 | -0.064 | 0.122 / 0.128 (2 MHz) |
| Eminence Legend 1258 (information) | -0.021 | -0.007 | -0.022 | -0.028 | -0.033 | -0.006 | +0.033 | -0.003 | -0.050 | 0.050 / 0.052 (2 MHz) |

- Acceptance (within 0.1 dB into its own speaker, 62 Hz-10 kHz): 0.043 dB; over a wider coil window than the one bought to (29-33 uH, 0.035-0.10 ohm here; the parts window is 0.035-0.050 ohm) with the
  shelf's tolerance corners (RPHF and RPHG +-1 %, CPHG +-5 %) and both bandwidths 0.083 dB (outwin60b.log).
- The chip's bandwidth still does not move the voicing: 2 MHz against 8 MHz 0.022 dB (0.023 today).
- Output impedance at the jack: 4.66 ohm from 62 Hz to 1 kHz (4.62 today), 5.07 at 8 kHz, 5.28 at 10 kHz (5.15 with a 2 MHz chip).
- Hiss at the jack (pahp_noise.py, hiss_paout.log): -53.295 / -29.206 / -26.663 dBV(A) against -53.289 / -29.198 / -26.657 at the
  three settings: unchanged.
- Infrasonic: the shelf acts only above 1 kHz; the stage's high-pass is unchanged.
- **The declared clipper moves** (stagefx.py, the surrogate at the natural level; stagefx_report.log, "stagedL" = the staged stage
  with the coil and its correction, against sk30 = the staged stage without them). It reaches its limit sooner:
  (final values: coil 000-0060, shelf 51.1k / 1.2 nF; the first coil's rows are in work/inblock/old_c0171/)
  - onset along Master: Gain 6 6.02 → 5.82, Gain 8 5.39 → 5.23, Gain 10 4.57 → 4.45 (F, no stage: 6.21 / 5.59 / 4.88);
  - time at the limit: G6 M10 2.47 → 3.56 %, G8 M10 4.57 → 6.12 %, G10 M8 3.37 → 4.53 %, G10 M10 6.71 → 8.56 %;
  - loudness -0.00 to -0.07 LU; pdl, squash and sustain within 0.02 dB (dB/s); R against F 0.9966-0.9993 (sk30 0.9975-0.9993);
  - Sag's loudness drop (held low E, Sag 0 → 10) 0.03-0.55 LU against 0.02-0.49.
  Together with the infrasonic stage the onset is now 0.36-0.43 of a Master unit earlier than the circuit without either.
- **Where the move comes from** (the design review's R7; onsetdec.py, onsetdec.log: the staged stage with the coil alone, the shelf
  alone, both, neither; the same playing set, Master bisected to 0.02; "coil alone" is the first coil, the shelf and both columns the final values (onsetdec2.log; the first values gave the same to 0.02); the limit judged at the chip's pin inside supply.clip, before
  the coil, as the chip clips on its own output):

  | onset along Master | neither | coil alone | shelf alone | both |
  |---|---|---|---|---|
  | Gain 6 | 6.00 | 5.98 | 5.80 | 5.78 |
  | Gain 8 | 5.37 | 5.37 | 5.21 | 5.20 |
  | Gain 10 | 4.57 | 4.57 | 4.43 | 4.43 |

  The coil does nothing measurable (the first coil's 0.05 dB of loss and 0.2 ohm at 1 kHz). The whole move is the shelf, and not through its
  +0.18 dB at the top: it is the shelf's step response on Q4's clipped flat tops. The shelf is 1 + (Rf / Rg) x s tau / (1 + s tau),
  so every fast edge overshoots by Rf / Rg (2.1 % with the first values, 2.0 % refit) of the edge's height, decaying over 70 us. A flat-topped swing from -A to +A is
  an edge of 2A, so the peak at the chip rises by up to 4.3 % of A (+0.36 dB; the impulse response's sum, 1 + 2 Rf / Rg, bounds it).
  Measured on the surrogate (shelfdemand.py, shelfdemand.log): at Gain 6, Master 5.5 and 6.0, the chip's peak demand rises 0.29 and
  0.29 dB with the final shelf (0.32 and 0.32 with the first; shelfdemand2.log), its RMS 0.10 dB. Near the onset Master moves the peak about 1-1.6 dB per unit, so 0.3 dB is the 0.14-0.20
  of a unit above. SPICE cell (onsetspice.py, onsetspice.log; Gain 6 Master 5, 90 % mains, the full netlist with and without the
  shelf, its first values 47k / 1.5 nF): the chip's peak demand rises 0.26 dB with the shelf in SPICE and 0.29 dB in the surrogate
  at the same setting, so the surrogate's account of the move holds. In absolute terms SPICE has 0.28-0.32 dB more headroom than the
  surrogate in both cases (-0.83 / -0.57 dB re the limit against -0.55 / -0.25), so the surrogate places the onset slightly early,
  on both sides alike. The refit shelf (51.1k / 1.2 nF, Rf / Rg 1.96 % against 2.13 %) overshoots a little less.
  This is not a matter of where the lift is made. With the coil in, the speaker's voltage is kept as fitted only if the chip
  overshoots by what the coil rounds off, wherever the correction sits. So what the speaker sees is unchanged, and the chip works
  about a third of a decibel harder on clipped edges. That is the price of the coil (the design review, R7: the shelf stays).
  **So the power breakup now starts about 0.4 of a Master unit earlier than before the infrasonic stage** (0.36-0.43: 0.19-0.31 from the stage, 0.14-0.20
  from the shelf): a change to hear.

**The chip's bandwidth does not move the voicing.** With a 2 MHz part against an 8 MHz part, the response into the speaker from
62 Hz to 10 kHz moves at most 0.022 dB, and the output impedance 4.60-4.62 against 4.62 ohm. Ordinary 1 % tolerances on Rsense, Rf
and Rg give ±0.07 to ±0.16 dB.

**Other parts with a stated minimum stable gain:** none.
- OPA2140 (SBOS498F): its bandwidth is given at unity gain and its own circuits use it as a buffer.
- OPA2134 (SBOS058B): "unity-gain stable".
- OPA1655 (SBOS901C): no minimum stated; it is specified at G = 1.

## The short detector, latched (2026-12-16, the design review's rulings R3, R5 and R6)

**Old MOSFET, void** (2026-12-24): every protection time and safe-operating-area figure in this section. The latch's logic stands; its resistors and the switch's closing
(0.92 s now, against the 0.157 s below) have changed since, see "The protection at 70 C".

**What it is** (spice/short_detect.py, written to go into the family's speaker-switch block beside detector()). It opens the switch
when current flows in the speaker's return while the jack's hot terminal stays near ground, and holds it open until the power is
cycled.
- Sense: an OPA2134 (both halves) makes +4 and -4.02 x the 0.22 ohm sense resistor's voltage (10k / 30k; 10k / 40.2k).
- (2026-12-23: every MMBT5551 here is now a BC846B, and the latch's and the delay's values are those of "The protection at 70 C".)
- Current legs: two MMBT5551 (QSD1 for + current, QSD2 for -), each base through 47k with 47 nF to ground (2.2 ms) and a 1N4148
  holding it above -0.6 V. They trip at 1.1-1.4 A of return current (70-0 C).
- The jack veto: the hot terminal (18k) and the -4.02 x sense output (8.2k) summed at sjv; two MMBT5551 clamp the legs' bases while
  |v(jack)| > 1.9 ohm x |I| + 2.0 V. A load above 1.9 ohm never trips, whatever the current; a 4 ohm load is vetoed (from 0.9 A)
  before the legs would conduct.
- The action: the legs' collectors pull the block's delay capacitor through 470 ohm. That capacitor is also the detector's
  integrator: the legs must take its charge against the delay resistor's feed before the switch moves.
- The latch: QSH (MMBT5551) clamps the delay node at its saturation voltage once it is down; QSC (MMBT5551, base from the delay node
  through 4.7M) holds QSH off while the node is up. QSH's base is fed through 1M from CSM (2.2 uF film), which charges from the +
  reservoir through 4.7M and empties into it through a 1N4148 at power-off; RBLD (1M) across CSM holds it at about a sixth of the
  reservoir, so the latch lets go a few seconds after the mains stops (below). At power-on CSM is empty, so the normal delay runs;
  the delay node passes QSC's threshold (about 50 ms) long before CSM can light QSH.
- The block's delay values change to **RPDL 1M, CPDL 2.2 uF film** (the family's 100k / 22 uF has the same 2.2 s time constant; the
  smaller capacitor empties ten times faster on a trip). The switch still closes at 0.157 s (bench).
- Parts: OPA2134; MMBT5551 x 6; 1N4148 x 3; 10k x 2, 30k, 40.2k (1 %), 47k x 2, 18k, 8.2k, 470, 4.7M x 2, 1M x 2; 47 nF x 2;
  2.2 uF film (CSM). RPDL / CPDL replace the block's 100k / 22 uF.

**Why it latches instead of retrying** (the design review asked for the heat under perpetual retry at 132 V). With plain retry and the
delay lengthened (4.7M / 2.2 uF, a retry every 0.39 s), into a hard short at hot drive and the chip's 11.5 A limit (shortbench.py,
stiff +-30 V rails, sb_hot_short.log):
- the chip 0.70-0.74 J per retry, 1.8-2.2 W mean; the Zobel and the 10 ohm across the coil 0.00 W (the short is downstream of both);
  the switch 0.14-0.19 J per retry, 0.4-0.9 W mean. All of that is far inside the ratings.
- But each retry closes the switch into a live short. The VOM1271 charges the IRLB4030s' gates over about 30 ms, so they spend 2-5 ms
  at 19-27 V and up to 3.6 A (68-80 W). Infineon's safe operating area (IRLB4030PbF data sheet rev. 2.1, Fig. 8, Tc 25 C, single
  pulse) has its 10 ms and DC lines falling vertically at about 10-12 V: read on the figure and interpolated between its 1 ms and
  10 ms lines, every retry is outside it (soa.py, soa_hotS.log: over the line for 3-4 ms at 2-4 ms durations). The opening alone,
  from fully on, is inside: over the 10 ms line for 1.3-2.0 ms but under every interpolated line.
- A longer delay only spaces those closings out; a latch removes them. With the latch every closing is at power-on (0.16-0.24 s),
  under the LM3886's mute hold (3.1 s), into no current whatever the load.

**The bench, latched** (shortbench.py with every supply ramped from zero and the mute released at 1.0 s, earlier than the real
3.1 s; run_sb_latch.log without RBLD, sbB_bleed.log with it: the same trips, latched, the opening at 84-152 W inside the safe
operating area):

| case | switch | trip after the fault | chip in the fault (first 50 ms) | then |
|---|---|---|---|---|
| a short across the jack from power-on, 11.5 A limit | closes at 0.157 s (idle) | 4.4 ms after the mute releases | 0.75 J, 214 W peak | open, latched |
| the same, 7 A limit (the sheet's minimum) | as above | 4.4 ms | 0.73 J, 197 W peak | open, latched |
| a short while playing hot (82 Hz, 1.71 V peak at the chip's input) | closed | 5.9 ms | 0.89 J, 214 W peak | open, latched |

**The table above is the first build's. With the present parts** (2026-12-23; `shortbench.py`, mute released at 1.2 s, the switch closed at 0.92 s; a bench deck, so the stamp says STUDY; tree
card-change@cfdf023, clean). Only the switch's times are given: the bench read its peaks from an interpolated output, and the MOSFET changes, so energies and peaks are to be taken again.

| case | the switch opens | then |
|---|---|---|
| a short from power-on, or put on at 0.4 s or 1.0 s; 11.5 A and 7 A limits | 5.8 ms after the mute releases | stays open |
| a short put on while playing hot | 5.1 ms after it | stays open |
| its own speaker, and 4 ohm, played hot | never | |
| **the mute defeated** (released at 0.05 s), a short from power-on | closes into the short 8 times in 0.17 s, 2.3 to 3.7 ms each, then stays open | the case the mute hold is there to prevent |

- The opening's worst instant: 145 W (43.0 V, 3.37 A) on the amp-side MOSFET, inside the safe operating area at every duration
  (soa.py at Tc 25 C). The other MOSFET sees 1 W.
- After the trip the chip only plays into its Zobel: 1.63 W (its quiescent draw). The Zobel and the coil's resistor: 0.00 W.
- The chip's event (about 0.9 J, 5 ms near 200 W) happens once per power cycle; the LM3886's own current limit and SPiKe protection
  carry it.

**No false trips** (the same bench, mute at 1.0 s): its own speaker at 82 Hz, 1 kHz and 40 Hz hot; 4 ohm; its speaker with 100 nF of
cable; the hot +12 dB recorded playing (powerclip's sk_hot_L12, 14 s). With the legs' collectors on a fixed 5 V instead (SB_PROBE;
run_sb_probe.log), what the legs sink on those loads: on sines 25-36 uA at most, 0.3-0.9 uA mean, never more than
104 nC in any 100 ms (on 4 ohm and at 1 kHz nothing); on the recorded playing 1.2 mA at the worst instant, 0.30 uA mean, at most
2.8 ms at a time over 6 uA and 1.43 uC in any 100 ms. A short: 10-18 mA continuously. The delay capacitor holds about 30-40 uC above
the trip, so the worst 100 ms of real playing takes it down by about 0.65 V of its 13-21 V, a margin of about 25 in charge.

**The latch alone** (latch_dc.py; latch_dc.log without RBLD, latch_dc_bleed.log with it; 0 / 27 / 70 C, QSH / QSC beta 242.6 and the
sheet's minimum 80, reservoir 24 and 30 V): before the trigger the delay node is at 7.7-9.6 V at 1 s; CSM is at 0.14 V when the node
passes QSC's threshold (QSH dark); latched, the node sits at 0.06-0.07 V and the LED is dark; at the next power-on (0.5 s at 0 V) the
delay runs again.

**Plugging and unplugging the speaker** (the design review's R7; run_sb_plug.log, the same bench: the jack shorted for 2, 5, 10 or 30 ms
at 1.4 s, then the speaker in (plug) or out (pull); idle, and playing hot at 82 Hz, 36 V of demand):

| | 2 ms | 5 ms | 10 ms | 30 ms |
|---|---|---|---|---|
| plug in, playing hot | no trip (7.2 A peak) | no trip (7.4 A) | trips at 6.0 ms, latched | trips at 6.0 ms, latched |
| pull out, playing hot | no trip (7.2 A) | no trip (7.4 A) | trips at 5.9 ms, latched | trips at 5.9 ms, latched |
| plug in / pull out, idle (5 and 30 ms) | no current, nothing happens | | | |

Every opening is inside the MOSFETs' safe operating area (143-151 W at 43 V, 3.3-3.5 A). So a plug's tip crossing the sleeve
contact while the amp is playing for more than about 6 ms latches the amp off; a quick or idle plug does nothing. README, in the
power section: "Do not plug or unplug the speaker while playing. If the amp goes silent after a short, switch it off for half a
minute."

**The release time and the hold** (2026-12-23, on the BC846B parts; `latch_reset.py`, `latch_dc.py`). The latch holds until CSM can no longer light QSH, so RBLD, which
divides CSM's level with RSM, sets how long the amp must be off. The + reservoir's own decay after the mains stops is from a power-cycle run (27 V, 12.3 V at 2 s, 7.6 V at 3 s, 4.4 V at
5 s, 2.9 V at 7 s; past 5 s extended at its last time constant, an estimate).
- **Released after 7 s off, still latched after 5 s**, at 0, 27 and 70 C and with BF 350 and 180. With RSM 330k, RBLD 200k and RSHB 200k, the first values on these transistors,
  it took 15 s (still latched after 10 s); so they were made 470k, 68k and 82k, and 280k, 40.2k and 48.7k since 2026-12-25, with the same 7 s. The first circuit took 7 s, 10 s at its worst corner. The README's "half a minute" stays.
- **The hold.** Latched at 24 V of reservoir (low mains), the most extra current the held node takes before the latch lets go is
  4.4 mA or more at 27 C and 5.4 mA or more at 70 C with BF 180, against 56 uA from the delay resistor itself: at least 80 and 99 times. `latch_dc.py` asks for 4 at every corner, 0 C included.

**Offsets** (2026-12-23). There is no DC servo. The feedback's foot stands on a capacitor, so an offset reaches the speaker at a gain of 1. With the LM3886's input offset at its sheet's
10 mV, its bias current at 1 uA and offset current at 0.2 uA through the two 20k resistors, and the infrasonic stage's op-amp at its 3.5 mV, all pushing one way, about 17 mV of DC stand at the speaker
(`offset_dc.py`): under 2 % of what trips the DC detector. The corner is an argument of the registered builders (`offset=`), with the chip's own offset ahead of its mute, where it appears at the
un-mute, or behind it, where the switch closes on it. Click figures taken without it are provisional.

**The offset trimmer** (2026-12-24). The rule for a power event: its band-passed peak at the speaker (20 Hz to 20 kHz) is at most 20 dB over the amp's own idle hiss at the speaker (rms,
A-weighted, Gain 5 / Master 6), with the DC at its guaranteed largest and over 0 to 50 C; if the parts cannot hold that, a trimmer goes in. The hiss is now -61.0 dBV(A) (0.89 mV), so the bar is 8.9 mV.
It was 23 mV at the hiss of the circuit before: the quieter amp has the stricter bar. When the family's switch opens, the cone springs back and rings: the click is about the standing DC over the speaker's electrical Q, which a resistor load hides. The worst speaker
found is the EVM12L Classic (55 Hz, Qms 4.37, Qes 0.245): 14.3 mV from 5 mV with the UH-20's opening (2026-12-24). So at most 3.1 mV may stand (to be redone with this amp's own opening),
and the parts guarantee only 16.9. So: 100k multi-turn across the regulated +-15 V, its wiper through 10M to the foot of RPG. That foot stands on 100 uF, so no rail noise gets in, and the
trimmer's current can only go through the 20k feedback resistor. `offset_dc.py`: PASS; either end takes the worst offset past zero by 0.71 of it; set, a +15 V rail 2 % off leaves 0.4 mV and
half a percent of the wiper 0.3 mV.

**Drift, and a reading at build** (2026-12-24). The LM3886's sheet gives no figure for its offset over temperature. An estimate for the worst chip it allows (10 mV, 0.2 uA of offset current): a bipolar
pair's offset goes with its absolute temperature, 0.034 mV a degree; the offset current goes with the bias current, which falls from 0.145 uA at 0 C to 0.088 at 90 (SNAS091C, figure 13), through the
20k feedback resistor; the OPA2140 ahead adds 1 uV a degree at most (SBOS498F). Nulled to 0.5 mV after 20 minutes of silence, with the case near 30 C, such a chip could stand at 3.9 mV with
its case at 90 C, over the 3.1 allowed. So each amp is read: nulled warm, then the DC right after a cold switch-on, and again with the heatsink at 55 C after loud playing. The two may differ by at most
0.6 mV; if they differ by more, the chip is changed. The worst mix that passes that reading, each reading 0.05 mV off, stands at 2.2 mV at most from 0 to 90 C (`offset_dc.py`). Into the EVM12L that is a click of
6.3 mV with an opening that raises the DC 2.86 times; the bar allows 4.1 times. A slower opening step is not needed for it. The click rows are run with 2.2 mV standing.

**The chip's package is the LM3886T, on mica** (2026-12-24; the parts list had the isolated LM3886TF). The data sheet's 1 C/W from junction to case is for the bare-tab part: TI's AN-1192 (SNAA021B,
section 4.2, page 5) says that the molding on the isolated part's back raises it to about 2 C/W. The T with a two-mil mica washer and compound is 1.0 + 0.4 C/W (SNAS091C, "Heat Sinking"), so it runs about 0.8 C cooler per watt than the TF on compound (2 + 0.2). Its tab is at the negative rail: hence the insulating bush, the earthed heatsink and the ohmmeter check in README.

**Power, and which speakers (2026-12-24).** `cleanpower.py` drives the chip's input with a sine in steps up to far past clipping, on the amp's own supply. "Low" is 108 V with the chip's
guaranteed dropout, "high" is 132 V.

| into 8 ohm, W | 108 V | 120 V | 132 V |
|---|---|---|---|
| under 1 % distortion, Sag 0 | 23.0 | 29.9 | 37.5 |
| the most it gives, a flat-topped wave, Sag 0 | 37.9 | 48.9 | 59.0 |

The worst steady case for every part is a held note near 350 Hz, where the speaker's own impedance is lowest, at 132 V and driven far past clipping. No playing does that; it is the bound.

| held for ever, 132 V | 8 ohm speaker, 350 Hz | 4 ohm by mistake | rating |
|---|---|---|---|
| into the load | 65.9 W | 91.1 W | |
| LM3886, mean | 27.5 W | 39.8 W | |
| its junction, 40 C air (1.0 + 0.4 C/W and the heatsink below) | 104 C | 129 C | 150 C |
| output current, peak | 4.1 A | 5.8 A | 7 A guaranteed |
| sense resistor | 2.3 W | 5.0 W | 10 W (it was 3 W) |
| output coil (0.05 ohm) | 0.5 W | 1.1 W | 1.7 W ran about 40 C over the air |
| bridge, output current | 1.56 A | 2.32 A | 3.0 A in free air at 40 C (GBU4D, Vishay 88614) |
| each half of the secondary | 3.5 A | 4.8 A | 5.0 A (200 VA) |
| mains fuse F1 | 1.2 A | 1.6 A | T6.3A |
| each secondary's fuse, F2 and F3 | 3.5 A | 4.9 A | T5A |

- **8 ohm or more; 4 ohm is not allowed.** By mistake it harms nothing: the transformer's cutoff stays closed even with a tone held for ever (`worst.py`), and the chip, at 140 C then, protects itself.
- **What the preamp can ask for** (2026-12-24, `worst.py`). The bound above drives the chip's input with 4 V. The driver pair limits it to far less, so this search starts at the mixer: held tones from 82 to 700 Hz, sine to
  square-like, at every level up to the mixer op-amp's own limit, which covers every setting of the preamp, Treble 0 included. Beside it the hardest playing: the loudest second of Red Rocks and a held chord, both 12 dB over the
  recordings, Gain 10 and Master 10 with Treble and Bass at 0 and 10. All at 132 V, Sag 0, 40 C air:

  | the most of each | speaker | LM3886, die | each winding (of F2) | primary (of F1) | transformer's surface, winding |
  |---|---|---|---|---|---|
  | tones for ever, own speaker | 23.3 W | 29.8 W, 109 C | 2.46 A (49 %) | 0.80 A (13 %) | 69 C, 79 C |
  | tones for ever, 8 ohm resistor | 24.1 W | 26.4 W, 102 C | 2.33 A (47 %) | 0.77 A (12 %) | 68 C, 78 C |
  | playing, own speaker | 18.1 W | 24.5 W, 98 C | 2.03 A | 0.68 A | 66 C, 75 C |
  | playing, 8 ohm resistor | 23.8 W | 26.7 W, 102 C | 2.34 A | 0.78 A | 68 C, 78 C |
  | tones for ever, 4 ohm by mistake | 25.8 W | 45.0 W, 140 C | 3.07 A (61 %) | 1.02 A (16 %) | 74 C, 87 C |

  The hardest playing is Treble 0, Bass 0, not everything at 10 (15.3 W into the speaker there). With 4 ohm the cutoff stays closed. Limits: die 140 C, winding 100 C in playing, surface 74 C in playing (10 C under what the cutoff holds).
- **The chip's own protection stays out of the playing:** the hotter output device loses at most 26 W over 1 ms and 18 W over 10 ms into 8 ohm; the sheet's typical curve (SNAS091C, Fig. 11) at 75 C of case allows 105 and 71 W.
- **The speaker:** 30 W or more: over the most the preamp can make it carry for ever. Proposed, not yet ruled.
- **Heatsink:** Alutronic PR 163, 100 mm long (190 x 50 mm profile), fins vertical and outside the box. The maker measures 0.83 C/W at 40 W and 0.77 at 60 W (catalog 2018, page 55); below 40 W it gives nothing, and
  C/W rises as the power falls. Taken with the steepest rise any profile on that page shows (the PR 387, 10 to 30 W): 0.92 C/W at 27.5 W, so the junction is at 104 C and the heatsink 25 C
  over the air in the 8 ohm bound; with 4 ohm, at the maker's own 40 W point, 129 C and 33 C. The chip's guaranteed largest quiescent current would add about 2 W.
- **Three fuses and a thermal cutoff** (2026-12-24, `mains_side.py fuses 6.3 5 94`: PASS, 0 of 11 rows). One T4A in the live wire let 6 A flow for ever, 13 times the transformer's rated copper loss, and a shorted reservoir heat a winding for
  up to 109 s. So: F1 T6.3A in the live wire, F2 and F3 T5A in the two secondary leads ahead of the bridge, and a one-time thermal cutoff clamped to the transformer, in the live wire: SEFUSE SF94R0 (holds 84 C, open by 99). An SF90R0 holds only 79 C, 1 C over the 8 ohm bound's surface.
  - Switch-on, 132 V at the worst phase with the core's bound: 24 % of F1's melting I2t, 19 % of F2's: 48,000 and 100,000 times by Littelfuse's pulse table (Fuseology Design Guide). At least 3,000 are asked: once a day for eight years.
  - A shorted bridge diode or reservoir: F2 or F3 opens within 0.3 s, the winding 6 C up at most.
  - Overloads no fuse opens for: at 1.5 times F2 for ever the copper takes 2.25 times its rated loss, and the cutoff opens with the winding at 149 C, under 150 (the limit in a fault for class A by a maker's
    summary of IEC 62368-1; 100 C in normal use). The transformer's sheet names no class.
  - The surface, calculated: see the table above. Assumed: 8 C more in the box, the winding 20 C over the surface at the rated copper loss and in proportion to all the heat, the size and core loss of the same maker's AS-2224.
  - Not covered: about 1.6 to 2.1 times F2 (8.0 to 10.5 A rms in a secondary). There the fuse's sheet promises no opening time, and by the same proportion a winding could pass 150 C before the cutoff opens. It takes a
    fault that draws far more than the amp can and yet is no short: a power chip, a reservoir or a bridge diode that has failed to a few ohms and stays there for minutes.
  - All of it rests on the primary's resistance, 1.79 ohm, which is another transformer's (the 200 VA AN-2225): the AS-2220's sheet gives none. Measure it before the first power-up.
- **At switch-on** (`mains_side.py`): the bridge sees 117 A for a moment (150 A allowed) and 21.5 A^2 s (93 allowed).

**A short from the hot terminal to chassis: covered by the chip's own protection** (the design review's R7; run_sb_chassis.log,
run_sb_c60.log; the bench at +-30 V, 132 V mains). The jack is isolated, so this takes a wiring fault, or the lead plugged into
something whose earthed sleeve meets the tip. The current then returns through chassis, not the sense resistor. The detector sees
nothing, and the chip runs into its current limit on every swing: even a soft input is a large demand into a short, since without
the current feedback the stage is a voltage amplifier at a gain of 21. Idle, no current flows.
- **The macro** (current limit 11.5 A, no SPiKe and no thermal model, so an upper bound), playing hot at 82 Hz:
  - chip 189 W mean;
  - coil 2.89 W (000-0060; the first coil 000-0171, 5.02 W);
  - switch 0.52 W; the 10 ohm across the coil 0.03 W; the Zobel 0.00 W.
- On recorded hot +12 playing (first coil): chip 186 W, the 10 ohm 3.15 W (the playing's highs go through it), coil 4.81 W. With the
  7 A limit: chip 116 W, coil 1.87 W (first coil). A soft input (0.2 V at the chip): chip 175 W, the same as hot.
- **The chip cannot carry that, so it cycles.** SNAS091C ("Thermal Protection", p. 17): at 165 C die it shuts down, and it restarts at
  about 155 C. "A sustained fault will cause the device to cycle in a Schmitt Trigger fashion between the thermal shutdown temperature
  limits of 165°C and 155°C", which the sheet says limits the stress of a sustained fault. The sheet's thermal resistance is
  junction to case 1 C/W, plus about 0.2 C/W case to sink with compound. Even on an infinite heatsink at 25 C the average the die can
  shed while cycling is about (160 - 25) / 1.2 = 112 W. (With the mica washer, 2026-12-24, it is 135 / 1.4 = 96 W; the figures below keep the higher bound.)
- Everything else in the path scales with the chip's duty, so the bound for a short held indefinitely at 132 V is 112 / 189 of the
  macro's figures. The infinite heatsink is this bound's worst case: any real sink warms, the die reaches its shutdown sooner and
  the average falls, so the bound does not depend on the heatsink's figure. The real chip's SPiKe protection also lowers the current after its first milliseconds ("the limiting current drops
  with time once SPiKe protection circuitry is activated", p. 24), so the real figures are lower still.
  - **Coil: 1.7 W at most** (000-0060; 2.1 W at the window's 0.050 ohm). Estimated surface of about 35 cm^2 at about 12 W/m^2K
    (natural convection with radiation), about 40 C of rise. Retailer listings give Jantzen's enamel as class 155 (IEC 60317-35;
    secondhand, Jantzen states none). The first coil (about 18 cm^2, 0.070 ohm) would have taken 2.9 W, about 130 C of rise: over
    class 155 with any ambient. Hence the re-rating.
  - **The 10 ohm 5 W: 1.9 W at most** on recorded playing.
  - (**Old MOSFET, void** (2026-12-24): this row.) **The switch: 0.31 W** across the two IRLB4030s, no heatsink (62 C/W junction to ambient, data sheet rev. 2.1): about 19 C of
    rise.
  - **Wiring and jack:** up to about 6.5 A rms (11.7 A peaks) between the chip and the jack. So 18 AWG (1 mm^2) or heavier, and a
    speaker jack rated for 7 A or more (a parts-list line).
  - **The chip:** cycling on its own thermal protection, the case the sheet describes.
- So a held hot-to-chassis short survives indefinitely; the amp stutters at the thermal cycle while playing and is silent when idle.
  The fragment's "not covered" line now reads "covered by the chip's own protection; rows in DESIGN".

**The sleeve alone earthed** (an earthed load box): this shorts the sense resistor, but no fault current flows. The amp is then a plain
voltage amplifier at a gain of 21, with no current feedback, so its voice changes. Bench (run_sb_chassis.log, sleeve): into its own
speaker hot at 82 Hz, 3.4 A peaks, chip 10.3 W; at 1 kHz and idle, nothing unusual; no trip, nothing oscillates. Nothing to protect.
The noise-gain row is the "open" row's 21. README: "The speaker output floats (neither terminal is chassis): connect it only to a
speaker or an isolated load."

First build:
- before the first power-up, the ohmmeter check of the LM3886's tab against the heatsink (README);
- null the DC at the speaker terminals with the offset trimmer after 20 minutes on in silence (under 0.5 mV); then read it right after a cold switch-on, and with the heatsink at 55 C after loud playing: at most 0.6 mV between the two, or another chip;
- the transformer: compare its real size and core loss with the AS-2224's, which stand in for them in `mains_side.py` (no load: 3.2 W at 120 V, 5.6 at 140; 4.6 x 2.2 in); then, after an hour at full level into 8 ohm, the surface in the
  middle of the winding's height (calculated: 78 C at most in 40 C air at 132 V, so 38 C over the room), and right away the winding's temperature from its copper: T = (R hot / R cold) x (234.5 + T cold) - 234.5, under 100 C;
- confirm the trip on a real short at the jack (a 1 ohm 50 W resistor, then a wire), the latch's hold for a minute, and the release
  time after the mains is switched off (5-7 s expected);
- play into the chip's own current limit and out of it (a hot low E into 4 ohm): the limit's value on this chip, and how cleanly the
  output comes back from overload;
- hold a hot-to-chassis short while playing hot for ten minutes: the coil's temperature (estimated about 40 C of rise) and the chip's
  thermal cycling, against the bound above (the design review, R7).

**For the family** (the fragment's docstring, "What a family amp must provide"):
- the delay 432k / 2.2 uF (the integrator);
- every closing while the power amp is muted (the gates take about 30 ms to rise with the old MOSFET, void; the switch closes at about 0.9 s, so the
  mute hold must release later);
- the latch armed by the un-mute (the first build's 3.3 times at 1 s was with other resistors; `latch_dc.py` has the present ones);
- a chip current limit of a few amps or more (checked at 7 and 11.5 A);
- the + reservoir for the latch, +-15 V for the op-amp.

## Reverb send: a 150 Hz high-pass, a quiet recovery, and a bench rule for the send level (2026-12-15)

(The tables of 2026-12-15 are for the circuit of then: input F, a flat send, 201 of gain in the recovery. What replaced it is in the next section; the bench rule below is brought up to date.)

**What the tank's drive rating is.** From the maker's own application notes (Accutronics, "Input/output transducer impedance chart" and
"Drive circuit / overload margin chart"):
- Each input code has a "nominal drive current" at 1 kHz. Input F (Types 4 and 9 share the bobbins): 1,925 Ω at 1 kHz, 200 Ω DC,
  1,700 turns, 2.0 mA. Every code is the same 3.4 to 3.5 ampere-turns: A 28 mA x 124 turns, B 6.5 x 538, C 5.8 x 600, D 5.0 x 688,
  E 3.1 x 1,100. The overload chart draws it as "3.5 A-T nominal level". So it is a magnetic operating level, not a wire rating
  (4.6 mA in 200 Ω is 4 mW).
- The notes say to drive the coil "to near saturation", and that overload or saturation must be avoided because distortion makes the
  reverberation sound "muddy". That is the only harm named. The saturation figure they give, about 2.5 A-T, is below their own
  3.5 A-T nominal, so it cannot be taken as written. A secondary measurement (an 8 Ω coil) puts the onset near 31 A-T at 1 kHz and
  6 A-T at 100 Hz.
- The overload margin chart does not draw the tank's limit. It plots the headroom of the maker's op-amp driver (a 4558 on ±15 V)
  above the nominal level, for four coil impedances (read from the scan against its 10 dB scale bar). For the 1,475 Ω coil it shows
  about 18 dB at 100 Hz and 175 Hz (flat to about 450 Hz), falling 6 dB per octave to about 11 dB at 1 kHz: the driver's voltage
  limit against the coil's rising impedance. So the maker's own driver is built to run 11 to 18 dB over nominal before it clips.
  That is context, not a saturation figure.
- The notes ask for constant ampere-turns with frequency: a current drive, or a voltage drive rising 6 dB per octave.

**The criterion** (the design review's ruling): at the playing level, for any sustained note from 82 Hz to the top of the neck (1,175 Hz),
clean or clipped, the coil stays at or under the tank's saturation onset at that frequency. Nominal is where the tank is meant to be
driven, not a ceiling. For comparison, a classic valve reverb (a parallel 12AT7 into a 22.8k : 8 Ω transformer and an input A coil)
reaches nominal at about 25 mV peak at the guitar jack with its controls at half. Hard playing puts its coil at an estimated 0.2 to
0.35 A RMS, 25 to 45 A-T, 7 to 13 times nominal (an estimate from the published operating point, not a simulation of the valve).

**The model.** Input coil 200 Ω DC (the maker's figure; it was 261) with RD's 47 Ω, 0.305 H; output coil 200 Ω, 0.409 H.

**The send** now has a second-order Butterworth high-pass at 150 Hz:
- It is built around RD as a unity-gain Sallen-Key: CSD1 and CSD2, 10 nF each; RSD1, 68.1k, from the caps' junction to RD's output;
  RSD2, 158k, from RD's + input to ground.
- With the divider's 5k source it is within 0.36 dB of the ideal from 40 Hz to 2 kHz.
- RD's input bias through 158k puts at most 0.8 mV of DC across the coil.

**The recovery** (RR) is the quiet one, whatever the send: the OPA1655 (4.3 nV/rtHz) with Rg 100 Ω, Rf 20.0k, Cf 1.1 nF. That is the old
gain (201) and the old 7.23 kHz pole, with the network scaled down tenfold so its own resistors' noise falls with it.

Results at the hot corner with Reverb 10. RD's playing level is 3.30 V peak (the hard chord set at +12 dB). Sustained notes are sines
and squares (Clip 10's hardest case) at that peak (work/inblock/rvb.py, rvb2.py; tank model tools/spring.py):

| | the old send | HP2 150 Hz |
|---|---|---|
| coil, chord set at +12 dB | 1.79 mA RMS | 0.77 mA RMS |
| coil, chord set at +24 dB | 2.71 mA RMS | 0.84 mA RMS |
| coil, worst sustained note, sine | 7.92 mA (82 Hz), 13.5 A-T | 4.56 mA (175 Hz), 7.8 A-T |
| coil, worst sustained note, square | 10.3 mA (82 Hz) | 5.90 mA (175 Hz) |
| RR peak, chord set at +12 / +24 dB | 4.78 / 4.81 V | 3.39 / 3.65 V |
| RR peak, sustained 82 Hz | 13.0 V | 3.73 V |

RR's limit was 9.77 V then (3 dB under its guaranteed 13.8 V; since 2026-12-25 it is 13.8 V itself, see the next section). RR therefore no longer clipped anywhere on the playing set.

What moved in the wet sound, on the chord set: -8.3 dB at 100 Hz, -1.0 dB at 200 Hz, -0.2 to -0.3 dB above 400 Hz. The wet's total level
fell 3.1 dB, all of it below 300 Hz. Making the level up in RR (201 to 275) was rejected: it left the wet 2.5 dB brighter above 400 Hz.

Hiss at the speaker, dB(A), jack shorted (work/inblock/rvb_noise3.py). The dry hiss (Reverb 0) is -53.29:

| | Reverb 5 | Reverb 10 | Reverb 10 against the dry hiss | hot corner, Reverb 10 |
|---|---|---|---|---|
| HP2 150, the old RR (OPA2134) | -53.27 | -51.84 | +1.44 | -26.58 |
| **HP2 150, the quiet RR** | **-53.28** | **-52.44** | **+0.85** | **-26.65** |

**The send level is fixed on the bench, once, by this rule.** It is a design decision with a rule, not a judgement on the day:
1. On the bought tank, drive the input coil with a sine and measure the wet output's THD against the coil's RMS current at 100 Hz,
   175 Hz and 1 kHz.
2. The saturation onset at each frequency is the current at which the wet's THD reaches 3 %.
3. Compare each onset with this design's largest sustained current, in ampere-turns, clipped notes included (2026-12-25; milliamperes for the 1,100-turn input E): 3.4 at 82 Hz (3.1 mA), 4.9 at 110 Hz (4.5 mA), 6.8 at 175 Hz (6.2 mA),
   6.6 at 247 Hz (6.0 mA), 5.1 at 494 Hz (4.6 mA), 3.6 at 1,175 Hz (3.3 mA). If every one is at or under its onset, the send stands as it is.
4. If not, cut the send by the largest shortfall in dB (current over onset, rounded up to the next row) and make it up in the recovery's gain, from this table. The divider keeps its 4.8k, which the high-pass is designed
   for. Every coil current scales with the cut; the recovery's peak and the wet level do not move.

| cut | RDV1 | RDV2 | RRG | hiss at Reverb 5 | at Reverb 10, over the dry | hot corner, Reverb 10 |
|---|---|---|---|---|---|---|
| 0 dB (as designed) | 13.7k | 7.50k | 110 | +0.4 dB | +2.5 dB | +0.1 dB |
| 2 dB | 17.4k | 6.65k | 86.6 | +0.6 dB | +3.3 dB | +0.2 dB |
| 4 dB | 21.5k | 6.19k | 69.8 | +0.8 dB | +4.2 dB | +0.2 dB |
| 6 dB | 27.4k | 5.90k | 54.9 | +1.2 dB | +5.4 dB | +0.2 dB |

**Other bench checks on the bought tank**, made before the send's level is fixed:
- the input coil's DC resistance and its impedance at 100 Hz and 1 kHz;
- the output EMF at its nominal drive (3.1 mA RMS, input E) at 1 kHz and at its strongest resonances from 80 Hz to 1 kHz;
- with the amp at Gain 10 / Reverb 10, a held note on each of those: neither the recovery's nor the mixer's output may flatten (13.8 V). If one does, RRG goes up until it does not;
- howl: the tank mounted as it will stay, the cabinet where it will be used, Reverb 10, Gain and Master up to the loudest setting in use, strings damped: silence apart from hiss, also after a loud chord is damped.
  If it rings on, mount the tank softer or farther from the speaker, or raise RRG.

The tank's sensitivity (6.5 mV RMS out at the nominal drive) is a Type 4 figure, not from a Type 9 sheet. These depend on it: RR's gain,
the wet level, and RR's headroom.

## Bass has a taper of its own (2026-12-27)

On the stocked audio taper 62 % of what Bass does lay in the upper half of its travel. The family's rule allows 60 %. So the pot is made to order (Vishay P11A, 25k, `design.TONE_TAPER`), and what the knob does is spread evenly:

| Knob | 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| % of the track | 0 | 3 | 6.4 | 10.6 | 15.7 | 22 | 30 | 40.5 | 54.5 | 73.5 | 100 |

| Small signal, largest third-octave change per quarter (`knob_quarters.py`) | 0-2.5 | 2.5-5 | 5-7.5 | 7.5-10 | whole |
|---|---|---|---|---|---|
| Stocked audio taper | 2.4 dB, 21 % | 1.8, 16 % | 5.1, 45 % | 1.9, 17 % | 11.2 dB |
| Made to order | 2.6 dB, 24 % | 2.9, 26 % | 3.0, 27 % | 2.7, 24 % | 11.2 dB |

- The whole travel does the same as before, and so does the default: 3.3 stands on 12.02 % of the track, where 4 stood on 12 % (at most 0.008 dB of difference from 20 Hz to 20 kHz).
- The pot's normal tolerance is enough: with its total 20 % off, the engine passes the family's knob rule at all 16 settings (largest quarter 37.3 % of the whole, smallest 1.87 dB; a study build).
- Between the eleven points the curve is a monotone cubic, the same in the netlist (`design.ttap`) and in the engine (scipy's `PchipInterpolator`).
- Every other pot but Treble's, below, is linear and stocked.

## Treble has a taper of its own (2026-12-27)

With a linear pot 55 % of what Treble does lay in its first quarter. Its pot is made to order too (Vishay P11A, 100k, `design.TONE_TAPER`):

| Knob | 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| % of the track | 0 | 2.5 | 5.6 | 11.1 | 19.8 | 31.5 | 45.1 | 59.6 | 73.8 | 87.4 | 100 |

| Small signal, largest third-octave change per quarter (`knob_quarters.py`) | 0-2.5 | 2.5-5 | 5-7.5 | 7.5-10 | whole |
|---|---|---|---|---|---|
| Linear | 6.9 dB, 55 % | 2.8, 23 % | 1.6, 13 % | 1.2, 9 % | 12.3 dB |
| Made to order | 3.1 dB, 25 % | 4.8, 38 % | 3.0, 24 % | 1.6, 13 % | 12.3 dB |

- The knob still goes to the same full treble at 10. Hard picks there read too high once; the cure was Q2's new load and bias (above), not the end of this knob.
- The default is 7, on 59.6 % of the track, where 6 stood on 60 % (at most 0.05 dB of difference from 20 Hz to 20 kHz).
- Everything between is judged on what a player hears: 16 settings of the other knobs, the engine's renders, the family's rule (no quarter over 60 % of the knob's change or under 1 dB). With the pot's total at its nominal value, and with the taper alone 3 % off, all pass.
- **The total has to be within 10 %, not the usual 20.** Halves of the travel are held to 50 % here (the family allows 52.5): at 10 % off, one setting of 16 reads 50.5 (everything at 10); at 20 % off one reads 56.1. So the build text asks for 90k to 110k on the meter. These rows are the engine agent's study build of this law, from before Q2's new parts.

## Reverb: how loud, and how it follows its knob (2026-12-25)

**What was wrong.** On the four recordings, each amp at its defaults of that day (this one Gain 5 / Master 6), the wet part's loudness against the dry (the dry part fitted out of the difference of two renders):

| | Reverb 3 | Reverb 5 | Reverb 10 |
|---|---|---|---|
| Rickhouse before | -35.1 LU | -28.0 LU | -8.5 LU |
| Hanwell (a plate) | -8.4 LU | -3.2 LU | +3.9 LU |

Two 10k gangs in a row, their wipers loaded with 3.9k and 100k, gave -20 dB at half the travel, so the knob did next to nothing until about 7; and the return was low everywhere. (The tank model had also been 3.7 dB
too loud until 2026-12-24: `tools/spring.py`.) The target is about 3 LU under Hanwell, because a spring stands out more than a plate: -11, -6 and +1 LU.

**The circuit.**
- **The knob.** One 10k gang is a plain divider into the mixer. Its end resistance (Alpha: 10 ohm at most) alone would leave the wet about 59 LU under the dry at 0. The other gang, as a rheostat to ground behind
  499 ohm, shorts the return once more as the knob reaches 0.
- **The tank has input code E** (9EB3C1B; 800 ohm at 1 kHz, 1,100 turns, 3.1 mA nominal) in place of F (1,925 ohm, 1,700 turns, 2.0 mA). The same ampere-turns take about a third less voltage, and voltage is what the driver runs
  out of. Its DC resistance, 58 ohm, is from the maker's table for the Type 4, which shares its bobbins with the Type 9: a bench check.
- **The send lifts the highs, the recovery the lows.** The coil's current falls with frequency, so above some 500 Hz it lies far under the tank's limit. The driver gives 12.7 dB more there, and the recovery needs that much
  less gain where its hiss is heard. RSD1 goes to the driver's inverting input, which follows its + input, so the 150 Hz high-pass stays as it was.
- **The tank's load is 332k, not 100k.** Across the output coil, 13k at 5 kHz, a 100k resistor's own noise was louder there than the op-amp's.
- **The mixer runs 4.8 dB lower, dry and wet,** and an OPA1655 between the Master's two gangs gives that back. Without it the recordings 12 dB up at Gain 10 / Reverb 10 asked the mixer for 20 V, and a clipping mixer clips the dry
  sound too. The stage has to follow the Master's first gang (ahead of it the same peak would clip there). Behind both gangs it cost 1.4 dB of hiss at Master 0; between them it costs nothing.
  Its offset and its bias current stop at the 220 uF behind it (offset_dc.py: PASS, unchanged). Dead at either rail, or that capacitor open: silence and no DC at the speaker, 12 V across the capacitor (25 V part). It draws 3.9 mA more
  from each 15 V rail, 97 mA in all.
- RREVP, 1 Meg: with the divider's wiper open the mixer's input would float.

**What it does** (ngspice, small signal, pot ends at 10 ohm; the levels are the engines' -8.5 LU plus the circuit's change):

| Reverb | 0 | 1 | 2.5 | 3 | 5 | 7.5 | 10 |
|---|---|---|---|---|---|---|---|
| wet against dry, LU | -91 | -21.8 | -13.2 | -11.7 | -7.2 | -2.9 | +1.7 |
| hiss over the dry, dB(A) | | | | +0.15 | +0.41 | | +2.5 (before: +4.1) |

- The wet's tone, 82 Hz to 5 kHz: -0.03 to +0.12 dB per third octave against before.
- The dry sound: within 0.02 dB at every Master position; the hiss at Reverb 0 within 0.03 dB, Master 0 to 10.
- Large signal, the whole amp, Reverb 0, today's circuit against this one (ngspice): the lead at Gain 5 / Master 6 +0.004 dB, the rhythm part at Gain 7 / Master 8 +0.009 dB, the rhythm part 12 dB up with everything at 10 0.000 dB; no third octave
  within 60 dB moves by more than 0.019 dB; the difference lies 60 to 71 dB under the sound.
- The stage between the Master's gangs is never what limits first. The driver pair is at its limit from 0.5 V at its gate, 29 dB under the stage's own. At Reverb 0 the stage gives 4.5 V at most (12 dB up, everything at 10); at
  Reverb 10 the wet's peaks take it to its limit for 2.6 % of the time (a held 247 Hz: 15 %), at Gain and Master 10 only, where the pair has long been square.
- Room, Gain 10 / Master 10 / Reverb 10, the four recordings and a chord 12 dB up and held notes from 82 to 1,175 Hz, Clip, Treble and Bass at 0 and 10 (the engine up to the mixer's input, then calculated with the tank model), of 13.8 V:
  driver 10.2 V, recovery 12.5 V, mixer 12.6 V. The largest come from the tank model's resonance at 247 Hz.
- **The recovery has its own margin: under 13.8 V, the op-amp's own limit, with 0.8 dB left (12.5 V).** The 3 dB kept there from 2026-12-15 (9.77 V) no longer holds. It was a general reserve; the level asked for now
  needs it, only a held note on the tank's strongest resonance with everything at 10 and 12 dB over the recordings comes that near, and if the bought tank is louder the bench check below finds it and RRG takes it back.
- The coil: 6.8 ampere-turns at most (a held 175 Hz, clipped). Published secondary measurements put the saturation onset near 6 at 100 Hz and 31 at 1 kHz; about 9 at 175 Hz is our interpolation.
- Faults: a broken track or the second gang's open wiper gives at most full reverb (0.4 dB more at 10). The driver dead at a rail: the wet is gone, the dry
  sound plays on, no DC at the speaker; its current limit (40 mA) leaves 0.1 W in the coil's 58 ohm and as much in the 47 ohm.

**Howl.** How strongly a tank picks up the speaker is not in any published figure we found, so it cannot be worked out without the cabinet. Behind the tank the gain at Reverb 10 is 10 dB higher in the lows than before and about 4 dB
lower in the highs; lower on the knob it has risen by the knob's new law too. The build guide has the check.

## What each accepted result's circuit left out (2026-12-25)

No single run holds the whole amp with everything around it: that would take hours each. This is what the decks behind the accepted results do not contain. The effects are **estimates**
from the figures beside them unless a measurement is named; nothing was run again for this table.

Checked by building both registered decks at every knob's 0 and 10 and at every load, and comparing them element by element with the full deck:

- Gain, Treble, Bass, Shade, Sag, Master and Reverb leave nothing out at either end. Sag's four op-amps and the 0.22 ohm sense resistor are there at Sag 0.
- At Clip 0 the share stage had no lead capacitor until 2026-12-27. That was the circuit: the switch has none in that position (now 47 pF is always there).
- A plain load (8, 4 or 3.2 ohm) takes the place of the speaker's own seven elements and nothing else. The sense resistor stays, in the heat, fuse, output-network and short-circuit benches too.
- 26 text replacements in the check tools had no test that they find their text. All of them did.

| Results | What their circuit does not have | Effect (estimate) |
|---|---|---|
| Shade, drift, the smooth rise, what a loud note leaves behind, hiss, Q2's bias, the offset corners, the signal that drives the playing-power bench (stiff supply) | The transformer, so the chip's rails do not fall under load; the regulators; the protection, speaker switch and mute | None on small signals. Where the chip clips, the real rails are lower and it clips a little earlier. The smooth rise's steepest points are under -50 dBFS, where the rails are not loaded |
| Every op-amp's room, power breakup along Master (transformer supply) | The regulators (ideal 15 V and 22 V), the protection, switch and mute | None: with both hard recordings 6 dB up the 15 V regulators still have 7.2 V across them at 108 V (`regulators.py`, measured) and need 4 |
| Hum (transformer supply, the 22 V rail as built) | The protection, switch and mute; the pickup's, wiring's and field's hum | About 0.7 dB more ripple from the protection's load, below. No line changes sides: the nearest is 14.9 dB under the hiss of its band, and every one is 30 dB or more under the threshold of hearing |
| Heat, winding and fuse rows (the power stage and its supply, driven with the recorded signal) | The protection's load on the reservoirs, below; the switch and mute | 1 % more current in each winding, 2 to 3 % more copper loss. Added by calculation when the rows are read; a row left with under 10 % of room is run again |
| The mains lost, at rest and loud (the power deck) | The protection's load on the reservoirs, below. The op-amps draw their typical current, not the most | At rest the reservoirs fall about 6 % faster, but the mute closes through pin 8's own supply. Loud, the speaker's current decides. Both are run again with the load and the sheets' maximum currents |
| Any run at Reverb over 0 that is given no tank signal | The springs' return: the recovery stage is there but its input is silent | None on the op-amps' room, which was run with a tank signal; the hiss adds the springs by calculation |

**The protection's load.** The speaker protection takes 8.0 mA from each 15 V rail, and the rail-level mute 3.2 mA from +15 V and 0.5 mA from -15 V: 11.2 and 8.5 mA together (operating point, measured). Their parts are in the power deck, but
the constant that stands for the regulators' load on the reservoirs was worked out from the signal circuit alone. **Since 2026-12-25 it includes them** (`netlist.reg_draw`): 108 mA from the + side and 105 mA from the -, and 134 and
131 mA with every op-amp at its sheet's highest supply current (`iq="max"`, a named corner in the stamp).

**Edits that find nothing.** Since then every deck stops the run when a text replacement finds nothing in it, and the stamp names what a deck leaves out: a stiff supply, no speaker switch, no signal from the springs.

## Kept checks added with this circuit (2026-12-15/16)

Each is rerun when the part of the circuit it watches changes. They are in verify/ (moved from the work area when the circuit was
applied, 2026-12-16), with their shared stimuli and loader in verify/kept_common.py; they write under work/verify_kept/.
- **tpic.py: the time picture's mid-note dip.** It is measured at the hot corner and at G10/M1, natural against +12 dB, against
  the captures' largest + 0.5 dB (1.15 dB).
- **knobmove.py: infrasonic from knob moves at the hot corner.**
  - It covers every level-moving knob (Gain, Master, Treble, Bass, Clip, Shade, Sag), both directions.
  - Each knob moves at rest and during an A2 hard pick, natural and +12 dB.
  - The limit is 2.25 V below 20 Hz at the speaker, against the picks' own share.
- **expand.py rise: a note never gets louder faster than it is played.** The output may not rise by more than 1.15 dB per dB of input,
  from -60 to -2 dBFS. In ngspice, the whole amp at Master 10, Shade 0, Sag 0, Gain 2.5 / 5 / 7.5 / 10 (2026-12-25): the steepest is 1.005 at
  110 Hz, 1.001 at 220 Hz and 1.000 at 440 Hz, always below -50 dBFS, where the amp is still linear. PASS at 0 of 28 settings over. 110 and
  220 Hz were run at Clip 0, 5 and 10, 440 Hz at Clip 0 only. The settings above Clip 0 are repeated when Clip's final steps are in.
- **onset.py: where power breakup begins along Master**, in the whole netlist in ngspice, at Gain 6 / 8 / 10 (2026-12-24). It takes the place of stagefx.py, whose figures above came
  from the stand-in engine of that week and cannot be run again; they stay for the comparison between circuits, not as this amp's onset.
- **powerclip.py: the LM3886 on real playing at 90 % mains.** It reports the demand, the time at the limit, and real against open rails, in ngspice. (Its engine half, pclip_sur.py, was withdrawn
  with the engine on 2026-12-24.)
- **outlr.py final, outvoice.py, outwin2.py: the output network.** Every load's least noise gain at 8 and 2 MHz (at or above 10 at
  the coil's -3 % with a 2 MHz chip), the response into the amp's own speaker against the circuit without the coil (within 0.1 dB,
  62 Hz-10 kHz, over the coil's window and the correction's tolerances), the output impedance. Rerun when anything between the
  infrasonic stage and the jack changes. With fig49loop.py's phase margin on the data sheet's open-loop curve.
- **shortbench.py, soa.py, latch_dc.py: the short detector.** From power-on with the mute hold: a short from power-on and while
  playing (trip time, chip energy, latched afterwards), the opening against the IRLB4030's safe operating area, and no trip on the
  amp's own speaker (40 Hz, 82 Hz, 1 kHz, recorded hot playing), 4 ohm and 100 nF of cable; the latch alone at 0-70 C and beta 80.
  SB_PROBE gives the legs' own sink current on each load (the margin). Rerun when the switch block, the sense resistor, the coil or
  the delay changes.
- **models_check.py: the op-amp macros are monotone** at every supply span (the switch-on stall's cause), and
  **no_programmable.py: no programmable part** anywhere in the parts list, the switch block's BOM or the netlist.
