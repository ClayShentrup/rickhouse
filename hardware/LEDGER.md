# Rulings ledger

Every design ruling of the review since December 11, 2026, against this tree: what was decided, and the place and value that show it is built. A ruling that is accepted but not in the
circuit is the kind of fault nobody hears about until the amp is on the bench, so the open ones come first. `#n` is the number of the review message. Kept up to date in the same commit as each
change. Paths are under `hardware/`.

State words: **waits** = decided, and held until the family's part it depends on is released; **open** = to be done before the circuit lock; **later** = belongs to the plug-in or to production;
**done** = closed since the list was made, with the date.

## 1. Changes a part or a value

| id | ruling | what the tree has | state |
|---|---|---|---|
| #124, #127, #128, #134 | The speaker switch's MOSFETs are CSD19536KCS (the IRLB4030's safe operating area does not hold on a slow opening), with a soft gate (30k, 1 uF) for ordinary openings and a TCET1100 that opens it fast on a fault. | `spice/speaker_switch.py`, `spice/design.py` DC_PROTECT, README parts list: IRLB4030 x 2, neither the soft gate nor the coupler | waits for the family's switch block. Every protection time and safe-operating-area figure is on the old MOSFET and is void until then |
| #117, #118 | The switch opens when the mains is lost, by a sense on the secondary that empties the delay node. | no mains sense anywhere in DC_PROTECT; the switch stays closed until the reservoir can no longer light its LED (`switch_mains.py` shows how long) | waits for the same block |
| 12-25 (UH-20) | 47k across the VOM1271's LED, so that hot leakage can't hold the switch closed; the delay's divider at 0.56 (RPDL 242k, RPDB 220k, CPDL about 3.9 uF); then the opening after a mains loss, at 70 C with every leakage in. | none of it: 0.68 uA through the LED at 70 C, three transistors at 1.6 % of the delay's feed (`offstate_rh.py`: 3 FAIL, limit 1 %) | waits for the same block |
| #76 | The resistor that ties the switch model's floating node down is 10 Meg, not 1G. | `spice/speaker_switch.py` RDUMMY 1G | waits for the same block (a model part only) |
| #200, #210 | Threshold decisions of the power sequence go to comparators on a reference. | the mute by rail level has them (`spice/mute_block.py`: LM4050, LM393B); the DC detector and the switch's closing do not | waits for the same block; the detector's present transistors were redone for leakage on 12-23 |
| #181 | The input's fault table also with the supply off and while it collapses; the series resistor grows if the follower's input current passes its sheet's maximum. | `spice/design.py` IN_RSER 100 ohm at the jack (ruled 12-24 in place of a larger RPI), IN_GUARDZ (BZX84C10 and 1N4148 on the guard); `verify/infault.py` | done 12-24 |
| #113 | The parts list names, as first choice, a J201 whose typical curve is the model card's. | README parts list: onsemi MMBFJ201 (`spice/models.lib`'s card is onsemi / Fairchild's) | done 12-24 |
| #160 | The heatsink's thermal resistance is read from a maker's measured curve at this amp's power, with the fins' orientation. | DESIGN.md, 'Power, and which speakers'; README item 9 | done 12-24: PR 163, 100 mm |
| #168 | Every parts-list line states tolerance and dielectric as it must be ordered. | README parts list, "How to order", for every line that names none | done 12-24 |
| #124 | A power event may put at most 20 dB over the amp's own idle hiss on the speaker, with the output stage at its guaranteed largest DC, 0 to 50 C; an offset trimmer if the parts cannot. | the rule and the trimmer in DESIGN.md "Offsets"; `spice/design.py` OFFSET_NULL 100k, 10M; `verify/offset_dc.py` | trimmer done 12-24 (16.9 mV guaranteed, 5.8 allowed); the events themselves wait for the mute's final edge |
| #158, #159, #169, #170, #173 | Pot travel, taper and tolerance scored by the family's method, stocked parts beside made-to-order ones. | nothing | later: production tolerance ranks last (#177); the pairs of laws that must cancel are listed before the lock |

## 2. Needs a run

| id | ruling | what the tree has | state |
|---|---|---|---|
| #210 | Hiss with the family's humbucker-and-cable fixture (8.2k, 4.4 H, 470 pF). | `verify/noise.py --humbucker` | done 12-24: -61.4 dBV(A) at Gain 5 / Master 6, -44.9 at Gain 10 |
| #171 | The hiss check lists every behavioral or ideal element and the part it stands for; none in the signal path uncounted. | `verify/noise.py`, head: macros, rails, reservoirs, tank; no behavioral source in the signal path | done 12-24 |
| #126 | The power amp at its guaranteed dropout and low mains; clean power stated as a range. | `verify/cleanpower.py`; DESIGN.md, 'Power, and which speakers'; README item 9 | done 12-24: 23.0 / 29.9 / 37.5 W into 8 ohm at 108 / 120 / 132 V |
| #134 | Delivered power, and from it the least speaker rating, with 25 K of margin for the voice coil. | `verify/cleanpower.py`: 65.9 W at most, held; `verify/playpower.py`: 15.9 W for a held chord, voice coil 12.0 W | proposed: 30 W or more; to be ruled |
| #134 | What stands at the speaker while the chip is muted is set by guaranteed figures. | no statement; the chip's sheet gives no DC in mute. The offset corner now has the chip's offset behind the mute too | open, with the mute rows |
| #122, #126, #129 | One line per op-amp: largest input and output against the sheet's guaranteed range, everything under 1 V of room marked; the input follower's figures; CB1's leakage voltage counted. | `verify/opmargins.py`; DESIGN.md, "Every op-amp's room" | done 12-25: none past a limit, three under 1 V at +12 dB with everything at 10 |
| #74, #83 | At Gain 10 and Clip 10 the Clip stage's distortion against the reference clipper's largest, within about 1.5 dB. | only the strings' balance is recorded; `verify/jubilee.py` compares stage with stage on the family's reference (12-24) | open: queued |
| #110, #144 | The level ladder over Gain and Master with Sag 0 and Shade 0, on the filter as built. | limits in DESIGN.md, no table; `verify/expand.py ladder` reads both limits from one sweep (12-24) | open: queued |
| #144 | Infrasonic from every level knob's movement. | `verify/knobmove.py` has the limit; no results | open |
| #146 | The onset's change read against the reference captures where one covers it. | compared with the circuit without the stage only | open |
| #117 | Mains off and on again after 1, 3 and 10 s at Sag 0 and 10. | `verify/switch_mains.py`: 0.1, 0.5 and 2 s | waits for the switch block; the long offs are added then |
| #165, #166 | The switch breaking the coil's current at Sag 0 on the negative rail, with finer steps. | paper table present, the row empty | waits for the switch block |
| #179 | Sag's effect over Gain and Master, the cause where it is dead, and the options. | DESIGN.md, "Sag"; `verify/sagfast.py`; `verify/sagmap.py` | cause found, ruled and built 12-24, its strength and the knob's evenness ruled 12-25: the droop works on the driver pair's tail; the whole-amp map is to be run on today's values |
| #167, #192 | The output stage's spread at four corners. | `verify/outyard.py`; it failed on the 20 Hz band from tolerances | later: production tolerance; the figures go into DESIGN.md before the lock |
| #75, #95, #88, #98, #102, #105 | The Clip steps' certification on a fresh seed, the SPICE compares at Clip 6 and 10, the distortion thresholds taken from it, the 16x against 32x renders, which contexts were fitted fine. | the plan only; the engine they judge is the Python stand-in, not the plug-in | later: gates of the plug-in, on the engine that ships. **One part of it is about the circuit** and stays before the lock: the level hold over Clip's steps in SPICE (`verify/clip_hold.py`) |

## 3. Text only

| id | ruling | what the tree has | state |
|---|---|---|---|
| #75, #105 | DESIGN.md and README show the Clip drive values that are built. | DESIGN's row and README's steps are an older fit; `spice/design.py` CLIPS is right | done 12-23 |
| #101, #102 | Say plainly that there is no real-time engine yet and that knob automation is a gate for the first release that has one. | nothing | done 12-24 |
| #152 | The coil's resistance window reads the same everywhere (0.035 to 0.050 ohm). | one line says 0.035 to 0.10 | done 12-24 |
| #168 | The phase margin with the chip's output resistance at 0.2, 1 and 3 ohm in place of 60.5 degrees. | `verify/fig49loop.py`, 120 rows: 60.8 degrees at least (0.2 ohm, a short at the jack) | done 12-24 |
| #151 | README says the top octave is voiced with the amp's own speaker. | README, power amp, after the output network | done 12-24 |
| #149 | The chip's current limit and its recovery from overload are on the first-build list. | not listed | done 12-24 |
| #126 | The input follower's range is recorded with figures, no change made. | partly | open, with the op-amp table |
| #119 | The DC detector's room against the speaker's worst DC. | 12-23: about 17 mV against 1.09 V (DESIGN.md "Offsets") | done 12-23 |
| #207, #208 | The worst diode current of the power cycles as a table line (0.0061 mA against 1 mA). | not in DESIGN.md | waits: the cycles are rerun on the new block |
| #130, #131 | The reverb tank's 2 mA is a nominal drive, not a rating; the text on the op-amp model matches the model. | README and design.py said otherwise | done 12-23 |
| #132 | README says the hiss at Reverb 10 depends on the bench step that sets the send. | only DESIGN.md says so | done 12-24 |
| #174 | American spelling. | British forms remained | done 12-23 |
| #178 | This ledger is in the repository. | | done 12-23 |
| #179 | Every tool whose figures are cited is in the tracked tree. | every module that `verify/` imports is in the tree or is the family suite's; `stagefx.py` and `pclip_sur.py`, which could not be ported, are withdrawn and `verify/onset.py` takes over | done 12-24 |

## 4. No longer needed

| id | ruling | why |
|---|---|---|
| #136 | The infrasonic floor with an ideal filter, beside the result. | the 30 Hz stage was accepted with its total at 1.54 V against 2.25 V (#144); the floor was asked for to choose it |
| #172 | Op-amp supply rejection in the hum check. | by arithmetic, 120 Hz, everything at 10: the reservoir's ripple at full output, 2.5 V peak to peak (3 A into 10 mF), is 0.72 V rms; through the LM317 (57 dB typical at 120 Hz with no ADJ capacitor) it is 1.0 mV on the rail; through the worst guaranteed rejection of any op-amp (OPA2134, 90 dB) 32 nV at its input; times the largest gain from the first stage's drain to the speaker, 50.2 dB, 10 uV or -100 dBV, against -54.9 dBV of hum at 120 Hz |
| #184, #190, #196, #205, #206, #210 | The off-state checker, the leakage table and the runner at stated versions. | later versions replaced them (12-23); the runner's present pair was written here and taken by the family |
| #204 | The OPA2140's guaranteed gain as a corner (the OPA1642's until 2026-12-26, the same 114 dB). | by arithmetic: its sheet guarantees 114 dB into 2k (SBOS498F), 5e5, and 108 dB from -40 to 125 C. Both halves are followers (Gain's section 2, the infrasonic stage), so the gain error is 2 parts in a million (0.00002 dB) and 10 V of output moves the input by 20 uV, hot 40 uV, against 0.22 mV of offset |
| #74 | The strings' balance restated at the present current. | the ruling was about the stage's ceiling, which the run in section 2 answers |

## 5. Superseded by later work

| id | ruling | where | what is there now | state |
|---|---|---|---|---|
| R1215.8 (#110-112, #126, 12-15) | Replace the Shade side chain with one of the screened forms and bound its envelope with a defined part. | DESIGN.md, 'Shade reads its own output (2026-12-23)'; spice/design.py SHADE | feedback-keyed form with LED + 1N4148 ceiling; later redesign | 12-23 |
| R1215.10 (#113-114, 12-15) | Each J201 position gets a measured accept window. | DESIGN.md, 'J201 parts and Q2's bias (2026-12-23)' | beta 0.92-1.66, \|Vp\| 0.30-1.15, IDSS 0.2-1.0 | 12-23 |
| R1215.26 (#123, #126, 12-15) | Q2 gets one set-once trimmer with a DC procedure and test point. | DESIGN.md, 'J201 parts and Q2's bias'; spice/design.py Q2_TRIM | 10k trimmer design with TP2 procedure (the 27k form is gone) | 12-23; 12-27 the trimmer works from a 10 V reference into a follower, and setting it is compulsory |
| R6b (#154-155, 12-16) | Latched detector: show short plug-ins, two README lines, a bleed to speed the reset. | spice/short_detect.py; DESIGN.md; README.md | latch and README lines present; 1M bleed and values later changed | 12-23 (latch resistors: RBLD 68k); 12-25 RBLD 40.2k with the rest of the latch, for its leakage hot |
| R6c (#154, 12-16) | Write the detector's assumptions so another amp can reuse it. | spice/short_detect.py docstring; DESIGN.md 'For the family' | present, but still gives the old 1M / 2.2 uF delay and close time | 12-23 (new delay values; text corrected 12-24) |
| #185 (12-17) | List each zener threshold with the current it runs at when it decides. | DESIGN.md protection section | no list; the zener form was rejected | 12-23 (power-on hold) |

## 6a. In the tree, but less than was ruled

Found on December 24, 2026, on reading the rows of section 6 again.

| id | ruling | where | what is missing |
|---|---|---|---|
| #208-209 (12-17) | Point measurements come from the solver's time points, never a resampled series. | `tools/tran.py` points="solver"; `verify/power_cycle.py`, `ratings.py`, `shortbench.py`, `dc_protect.py` | they read ngspice's output interpolated to a grid (`.options interp`); changed 12-24, and every peak they gave before is to be taken again |
| R1216.7 (#149, 12-16) | Dead-short detector works with or without chip oscillation, with a Zobel rating row. | spice/short_detect.py; DESIGN.md short detector | no oscillating-chip case was run; the coil is argued to prevent it. Open: one run, with the switch block |
| #179a (12-17) | Compute the regulator draw from the netlist, with a failing test. | spice/netlist.py reg_draw(); verify/selftest.py | the self-test asserts only that the draw is positive, so it cannot catch a wrong one; open |
| R6a (#154, 12-16) | Decompose the earlier onset (coil, shelf, both), confirm in SPICE, table in DESIGN. | DESIGN.md, output network | the SPICE cell was run on the first shelf and coil, not the built ones; open, with fig49loop.py |
| R1214.6 (#102, 12-14) | Show power-on and power-off speaker transients with and without the caps. | DESIGN.md, 'DC on the controls' | measured on the circuit of 12-14; waits for the click rows, which are held. Run them into the speaker model, at Qms 20 with the resonance at 50 and at 120 Hz, and the EVM12L Classic (55 Hz, Qms 4.37, Qes 0.245), never into a resistor alone |
| R1216.4 (#146-147, 12-16) | Report onset along Master and the change against F, with a kept onset check. | DESIGN.md same section; verify/onset.py | the figures were an engine's; `onset.py` takes them in ngspice (12-24), queued |

## 6. In the tree

Read off the tree on December 23, 2026, by a helper. For a check, this says that it exists, not that it passes. The rows that name a part value, a protection or a limit are read again by
`verify/ledger_check.py` (December 24), from the circuit's constants and from the parts list; the others have been read once.

| id | ruling | where it shows | value found |
|---|---|---|---|
| R1211.0 (#73, 12-11) | Spend 4x oversampling only where it is needed, and record where that is. | DESIGN.md, 'Oversampling: where the model needs 4x' | per-section rate table (1x for Q1/Q2, 4x for the clipping and power stages) |
| R1211.1 (#74-75, #83, 12-11) | Clip feedback strings near the reference clipper's up/down balance (about 1.2:1), ceilings only, no knee. | spice/design.py CLIPL; DESIGN.md, 'Clip: one string set, two ceilings' | **replaced 12-25**: 1 red LED + 2 Si up, 1 red LED down, both halves heard; two ceilings behind them |
| R1211.4 (#75, #88, 12-11) | Refit the per-step Clip drive on the new strings. | spice/design.py CLIPS C; README.md parts list, Clip row | **replaced 12-25 and 12-27** (twelve positions): 2.7, 5.4, 7.5, 7.9, 7.8, 7.4, 5.8, 4.4, 3.3, 2.4, 1.8 dB at 1 to 11 |
| R1211.5 (#88, 12-11) | Record the split between the fit set and the certification set. | DESIGN.md, 'Clip strings rebalanced' | 12-context corner + 24 LHS fit; fresh seed for certification |
| #76-77 (12-11) | Record the cold-start solver quirk; judge solver fixes only on full-length runs. | DESIGN.md, 'Solver quirk: cold start at a 0.1 us step cap' | section present |
| #75 (12-11) | State that the switch stays closed through power-off where it does. | DESIGN.md, 'Speaker switch at power-off' | statement present |
| #78-79, #82, #84 (12-11) | Whole-amp transients use gear solver sets; a smooth switch model is a cross-check. | DESIGN.md, 'Solver for whole-amp transients with the speaker switch' | section present |
| #80-81 (12-11) | Read the inductive break on the solver's own time points, with both peak definitions, the TVS rating and the margin wording. | DESIGN.md, 'Speaker switch: the inductive break...' | SMBJ33CA ratings, both peaks, corrected voltage sentence |
| #84, #86 (12-11) | Add the smooth switch variant as an opt-in that leaves the default card alone, with its deviations listed. | spice/speaker_switch.py, models(smooth=False) | default unchanged; docstring lists turn-off, VDS and energy deviations |
| R1212.1 (#92-93, 12-12) | Keep LED CJO at 50 pF and set TT from published speed data, with the source cited. | spice/models.lib TLHR5400 | CJO=50p TT=90n, source in comment |
| R1212.2 (#94-95, 12-12) | Share stage at one tenth impedance with the pad resistor to suit. | spice/design.py CLIPS R0, R0s | R0 3.32k, R0s 1.00k |
| R1212.3 (#95, 12-12) | Show Clip 6 and 10 noise is not worse with that change. | DESIGN.md, 'Clip strings rebalanced' / strings' capacitance section | SNR unchanged at Clip 0, 0.02-0.41 dB better at 6 and 10 |
| R1212.4 (#95, 12-12) | Hold and SPICE compare use a linear reference at the same setting. | DESIGN.md, strings' capacitance section | stated; the compare tool is not in this tree (see #179c) |
| R1213.1 (#98, 12-13) | A test-only switch that removes the Clip strings for the idle-strings gate. | suite folder work/suite/rh_render.py (outside this tree) | clip_strings argument present |
| R1214.3 (#101, 12-14) | Audit DC on every pot and trimmer and remove anything beyond a few mV. | DESIGN.md, 'DC on the controls: nine blocking caps' | audit and tables present |
| R1214.4 (#102-103, 12-14) | Fit the nine DC-blocking capacitors. | spice/design.py CLIPS Cgl/Cdv/Cpad, GAIN_CIN, SHADE Cin, MIX Cin, MASTER_CIN | 22u, 2.2u, 50u (2 x 100u back to back; 47u until 12-25), 220u, 1u, 4.7u, 220u (plus Gain's second-section cap, added 12-23) |
| R1214.7 (#102, 12-14) | Report worst-case leakage and bias current at 85 C. | DESIGN.md, 'DC on the controls' | present |
| R1214.8 (#102, 12-14) | Parts list states rating, type and tolerance for the blocking caps. | README.md parts list, DC-cap paragraph | types and ratings stated |
| R1214.9 (#103, 12-14) | Mixer input films at the smallest value keeping loss under 0.05 dB. | spice/design.py MIX Cin; DESIGN.md | 4.7 uF; response table present |
| R1214.10 (#101, 12-14) | Declare the knobs that are silent at zero. | work/suite/rickhouse.json mute_knobs (outside this tree) | declared |
| R1215.4 (#108-109, 12-15) | Check input blocking over a pick-level ladder before certification. | DESIGN.md, 'Input: a follower drives Q1's gate' | gate current, charge, recovery and loss reported |
| R1215.6 (#110-112, 12-15) | Input block: 2.2M to the gate reference, no series stopper, C0G, rated 2.5 V, fault table with times. | spice/design.py IN; DESIGN.md input section | Rbias 2.2M, Rpi 390, C0G 33p + 15p behind Rpi (47p at the jack until 12-25), 2.5 V rating, fault table present |
| R1215.7 (#111-112, 12-15) | Ladder limits from the captures (slope -0.27 dB/dB, loss 1.96 dB), with the capture table and caveats. | DESIGN.md, 'The level ladder's limits' | -0.270 / 1.96, 17-capture table |
| R1215.11 (#115, 12-15) | Compare Q2 candidates on harmonics, fit, hiss and spread sensitivity. | DESIGN.md, 'Q2's gate' | candidate tables and rejections |
| R1215.12 (#116, #120, 12-15) | Pick the Q2 follower part for noise and input range. | spice/design.py Q2_F | OPA1655, 100 Ohm |
| R1215.14 (#119, 12-15) | Show the circuit, not part matching, holds the speaker DC with unmatched pairs 20 K apart. | DESIGN.md, 'The pairs: the circuit holds the speaker's DC'; verify/pairs.py | 0.0000 mV over 96 pairings |
| R1215.15 (#119, #125, #127, 12-15) | Film leakage on a stated basis (PET 1/25, PP 1/20), 3 mV limit at each control. | DESIGN.md, 'Film capacitors' leakage' | basis and per-cap table |
| R1215.16 (#134-140, 12-15) | CJO is 220 nF polypropylene with no block or bleed, with both options' rows recorded. | spice/design.py CJO_C; DESIGN.md leakage section; README.md parts list | **replaced 12-25**: 100 nF PP into 301k / 100k, no block or bleed |
| R1215.17 (#129, 12-15) | Films holding DC next to a control or output become polypropylene. | README.md parts list | CC1, CST, CO4 are PP |
| R1215.19 (#126, 12-15) | B1 uses the OPA1655. | spice/design.py B1_PART | OPA1655 |
| R1215.20 (#126, #133, 12-15) | B3 taps a divider with make-up gain, shown before/after and described as measured. | spice/design.py STAG; DESIGN.md, 'B3: the stagger's tap' | k 0.611, gain 1.604; before/after present |
| R1215.23 (#126, 12-15) | Bound the reverb recovery stage from the tank's largest output. | DESIGN.md, 'Reverb send' | limit 9.77 V with peaks until 12-25; now 13.8 V, the part's own (12.5 V reached on a held 247 Hz, 12 dB up, Gain and Reverb 10: DESIGN.md, 'Reverb: how loud') |
| R1215.24 (#126, #129-130, 12-15) | Op-amp macro with input range, input diodes, load-dependent swing and current limit; stalled forms listed in the file. | spice/opamp_macro.lib OPAMPX and its comment | all four present; three stalled forms listed |
| R1215.25 (#120-123, 12-15) | Q2 follower form F is final, CGTOP stays 220 uF, rejected forms and stress tables recorded. | spice/design.py Q2_DRIVE, Q2_F; DESIGN.md, 'Q2's gate' | follower, OPA1655 100 Ohm; A1F/A2F/DCG rejected; tables present |
| R1215.31 (#134-136, #142, 12-15) | A high-pass between Q4 and the power chip removes the drive-shifting subsonics. | spice/design.py PAHP_STAGED; DESIGN.md, 'The infrasonic stage' | 330n / 820n / 3.09k (270n / 470n / 7.68k until 12-27), OPA2140; totals and corners reported |
| R1215.32 (#137, 12-15) | Guard the swing limits from crossing in every macro and add a supply-sweep monotonicity self-test. | spice/opamp_macro.lib; spice/power.py LM3886P; verify/models_check.py | guard present; self-test present |
| R1215.33 (#139-140, 12-15) | Keep the mid-note-dip check with its 1.15 dB limit and run it on the final stage. | verify/tpic.py; DESIGN.md | limit 1.15 dB; 0.14 hot, 0.01 G10/M1 (reads run files outside the tree) |
| R1215.34 (#129-132, 12-15) | Reverb: saturation-onset criterion, 150 Hz high-pass, quiet recovery, bench rule and table, tank checks, 200 Ohm coil. | spice/design.py REV, TANK; DESIGN.md, 'Reverb send' and 'Reverb: how loud' | Chp 10n, 68.1k/158k; rule and checks present; since 2026-12-25 input E (58 Ohm) by ruling |
| R1216.1 (#141-143, 12-16) | Jack resistor to the interface load (996k total), C0G provisional at 47 pF and marked as such. | spice/design.py IN, APOLLO; DESIGN.md; README.md | Rjack 1.82M, 33p + 15p, assumed 100 pF noted |
| R1216.2 (#144-145, 12-16) | Stage the 30 Hz filter only with dip, op-amp row, hiss and 5 % corner holding. | DESIGN.md, 'The infrasonic stage' | all reported |
| R1216.3 (#146, 12-16) | Declare the LM3886 as the power clipper, with the evidence. | DESIGN.md, 'The LM3886 is a declared clipper' | present |
| R1216.5 (#145-146, 12-16) | Power-amp input 20k with 68 pF C0G. | spice/design.py PA_IN_STAGED | 20k, 68p |
| R1216.8 (#149-150, 12-16) | Every stability row and a 62 Hz-10 kHz voice row at 2 and 8 MHz chip bandwidth. | DESIGN.md, 'The output network' | both bandwidths |
| #148-149 (12-16) | Check the chip's minimum noise gain of 10 against each load and state the finding. | DESIGN.md, 'The LM3886's noise gain against the load' | per-load table with sheet page |
| R1216.9a (#151, 12-16) | Air-core output inductor, smallest standard value passing every row, with DCR counted. | spice/design.py PA_OUT_STAGED | 30 uH, 0.040 Ohm |
| R1216.9b (#151, 12-16) | Rate the parallel resistor from its worst dissipation. | README.md parts list; DESIGN.md | 10 Ohm 5 W |
| R1216.9c (#151-152, 12-16) | Restore the response ahead of the chip within 0.1 dB (shelf on the filter op-amp). | spice/design.py PAHP_SHELF_STAGED; DESIGN.md | 604 / 51.1k / 1.2n (1k until 12-27); 0.043 dB |
| R1216.9d (#151, 12-16) | Report 8 Ohm and second-speaker rows. | DESIGN.md, output network | present |
| R1216.9f (#151, 12-16) | Sense resistor 1 %. | README.md parts list | 0.22 Ohm 10 W 1 % non-inductive (3 W until 12-24) |
| R1216.9g (#151, 12-16) | Short detector sized on chip heat and current limit, written for reuse. | spice/short_detect.py docstring; DESIGN.md | present |
| R1216.10 (#152, 12-16) | Cite the coil's tolerance and resistance from the maker and state the substitution window. | README.md parts list; DESIGN.md | Jantzen 000-0060; 29-33 uH, 0.035-0.050 Ohm |
| R1216.11 (#153, 12-16) | Run the no-programmable-parts check on the BOM and netlist. | verify/no_programmable.py | present, in selftest |
| R7a (#155, 12-16) | Keep the shelf and say what the chip does harder. | DESIGN.md; README.md | about a third of a dB stated |
| R7c (#155, #157, 12-16) | Show a hot-to-chassis short survives indefinitely and say so. | spice/short_detect.py; DESIGN.md | bound and coil figures present |
| R7d (#155, 12-16) | README: output floats, speaker or isolated load only. | README.md | present |
| R1216.12 (#156, 12-16) | 45 degrees phase margin on the sheet-fitted chip model with the loop broken inside. | spice/lmac.lib; verify/fig49loop.py; DESIGN.md | least 60.8 degrees |
| R1216.13 (#157, 12-16) | Coil temperature under a held short and chip thermal cycling on the first-build list. | DESIGN.md, 'First build' | both listed |
| R1216.18 (#162-163, 12-16) | A run counts only if the simulator exits cleanly, reaches its end and is not all constant. | tools/ngcheck.py; tools/tran.py; verify/spice.py | enforced |
| R1216.19 (#164, 12-16) | Refuse source tables that end before the stop time or use relative time. | tools/ngcheck.py sources() | enforced |
| R1216.20b (#165, 12-16) | Check the rectifier card's CJO and TT. | spice/models.lib D1N4007 | CJO=1e-11 TT=1e-07 |
| R1216.24a (#171-172, 12-16) | Regulators, filters, op-amp 1/f and supply rejection and the tank path are in the hiss figure. | verify/noise.py; spice/netlist.py noisy_rails; spice/design.py REG_NOISE | all counted; Master 0/1 and Reverb 10 rows |
| #175 (12-17) | Log how each operating point was reached and require a settle check after a fallback. | spice/ngrun.py | op_status, settle= and refusal of unchecked fallback |
| #177 (12-17) | No vendor is asked or quoted, and docs do not say one will be. | DESIGN.md, README.md | no such wording |
| #178b (12-17) | Every figure tool prints a hash of netlist, constants and engine, with overrides named. | spice/treestamp.py, spice/ngrun.py | stamp with STUDY label for overrides |
| #180 (12-17) | Docs state the Sag droop and that it measures nothing at Gain 6 / Master 8. | DESIGN.md, "Sag"; README.md Verification, Sag | overtaken by #179: the rheostats that measured nothing are gone, the docs give the new control's figures |
| #182 (12-17) | Leakage audit of very low-current nodes at 70 C, with named corners. | DESIGN.md leakage and protection sections (12-23); spice/leak.py | node table (over 50k) and protection table |
| #183 (12-17) | Off-state transistors: at most 0.2 V of base shift from hot leakage, no open base. | verify/offstate_rh.py; DESIGN.md protection at 70 C | rule checked; BC846B/BC856B |
| #183b (12-17) | Sheet-corner policy: binding for protection, reported with audible effect otherwise. | DESIGN.md, 'The protection at 70 C' and leakage sections | applied in both |
| #187-188 (12-17) | No draw from dead rails, output inside the rails, and a fast self-test. | spice/opamp_macro.lib; verify/macro_supply.py; verify/selftest.py | present |
| #188 (12-17) | LM3886 quiescent 50 mA typical with an 85 mA corner card. | spice/models.lib LM3886, LM3886_IQMAX | 50m / 85m |
| #189-191 (12-17) | One shared macro file: draw rail to rail, output funded by the pin that can supply it, powered match within 2 mV. | spice/opamp_macro.lib; verify/macro_equiv.py | present |
| #193 (12-17) | No output current from ground, single gate, full-range current table, midpoint clamps. | spice/opamp_macro.lib; verify/macro_rails.py | present (hash 8562de12) |
| #194, #199 (12-17) | Gate and current tables from the sheet data, including the chip's step at 8.1 / 8.5 V. | spice/models.lib qt/qf; verify/iq_vs_supply.txt | 9.2 mA at 8.1 V, 35.6 at 8.5 V; chip card breakpoints 16.2 / 17 V span |
| #195, #202 (12-17) | Use the family supply checker with funding and singular-matrix rows. | verify/macro_supply_family.py | hash 02758add matches |
| #197-198 (12-17) | Record the diode card's provenance beside the frozen macro and report peak diode current against 10 mA. | spice/opamp_macro.PROVENANCE.txt; verify/power_cycle.py | sidecar present; peak and over-10 mA findings reported |
| #197b (12-17) | Regulator program dividers in the netlist; the LT3014B divider stays a flagged assumption. | spice/design.py REG_ADJ and comment; spice/netlist.py | LM317/337 dividers in; LT3014B noted as not in |
| #200a (12-17) | Threshold events move to reference-plus-comparator ladders. | spice/mute_block.py | mute by rail level uses LM4050 + LM393B (the ruling named LM4040) |
| #201-204 (12-17) | Each card carries the sheet's typical open-loop gain at 2k. | spice/models.lib | OPA1642 126 dB, OPA1655 154 dB, OPA2134 120, LM3886 115 |
| #206a (12-17) | Deck builders register; the tree declares its layout in treestamp.json. | treestamp.json; spice/netlist.py, power.py | builder_roots and globs declared; builders register |
| #206b (12-17) | Power-cycle circuit lines come from a registered builder. | spice/power.py | power.build and power.protection registered |
| #210a (12-17) | Two-sided ride-through: 40 ms loss must not mute, a lasting loss must, at the worst corner. | verify/ridethrough.py | 108 V, IQMAX, -20 %, 6.4 Ohm (script; result not judged here) |

## 7. December 23, 2026

| ruling | where it shows | value |
|---|---|---|
| (12-24) LM3886T with mica and compound, an insulating bush, the heatsink earthed, an ohmmeter check before the first power-up. | README, power amp and parts list; DESIGN.md "Offsets" | 1.0 + 0.4 C/W against about 2 + 0.2 for the LM3886TF (AN-1192) |
| (12-24) One offset trimmer, set warm after 20 minutes in silence; past 5 mV of drift a gentler opening step, not a servo. | DESIGN.md "Offsets"; README | 100k, 10M |
| (12-24) Double fault, listed, no cure: with the mute defeated the switch closes 8 times into a short. The MOSFET's energy per event has to hold with the final part. | DESIGN.md, short detector | waits for the CSD19536KCS |
| (12-24) Every J201 on the family's measured card, J201MX. | `spice/models.lib`, `spice/netlist.py` cards(); DESIGN.md "J201 parts" | soft cutoff, 92 % at the knee |
| (12-24) Both pairs matched to 40 mV and 10 %, the reading error inside that; the -35 dB limit stays; the guide says how many to buy. | `verify/pairs.py` RULE and READ, `verify/j201_bag.py`; README parts list | readings within 30 mV and 6 %; 30 parts |
| Both pairs' tails split, 100 uF at the split. | `spice/design.py` TAIL | 36.8k / 562 ohm; 55.2k / 787 ohm; 100 uF |
| Q2's source capacitor 10 uF, its bias from a diode and a trimmer. | `spice/design.py` Q2_TRIM | 6.04k, 10 uF; 1N4148, 15k, 10k trimmer; superseded 12-27, below |
| (12-27) Q2's bias is stiff: a follower (Sag's spare amplifier) holds the source node through 150 ohm, set by a trimmer on a 10 V reference. What moves the drain after the setting stays within .38 V. | `spice/design.py` Q2, Q2_TRIM, STAG; `verify/q2rest.py`; DESIGN.md "J201 parts and Q2's bias" | 180k, 82k, 590 ohm, 3.9 uF, 150 ohm; LM4040-10; 11.3 V; stagger's amplifier x 1.464 |
| At 70 C no off transistor over 1 % of its on-current, no base moved more than 0.2 V, no open base. | `spice/design.py` PROT; `verify/offstate_rh.py` | BC846B / BC856B; 432k, 392k, 22k / 47 uF |
| The switch closes at 0.175 s or later, and after the rails stand. | PROT hold; `verify/switch_corner.py`, `verify/switch_mains.py` | 0.47 uF, 1M, 270k, 1N4148: about 0.9 s |
| The short detector's latch lets go after 7 s off. | PROT rsm, rbld, rshb; `verify/latch_reset.py` | 280k, 40.2k, 48.7k since 12-25 (470k, 68k, 82k before) |
| Clip's switch with a deck late: no jump or click larger than a plain 3.0 dB change of level at the speaker, down from the louder of the sounds before and after the move (12-25). | `verify/clip_turn.py` chord, control | CLIPS decks |
| A pick twice as hard is never quieter by more than 0.7 phon, everything at 10 (12-27). | DESIGN.md, '511 ohm above each of the Master's gangs' | RMTOP1, RMTOP2: 0.510 phon in the netlist, 0.690 without them |
| One open contact or broken wire at Clip's switch leaves the amp within 0.8 dB or quieter, at every position (12-27). | `verify/clip_lost.py`, also `wires`; netlist CS1FX; README.md, 'Six decks for four jobs' and the table of ohms | B and C on two decks each with their own wires, every common at its ladder's far end, two leads per end, 47 pF soldered in; opened and closed again under a chord, Clip's charges add at most 0.42 of a 3 dB step (limit 0.95), DC within 0.28 mV after 6 s |
| Memory after a loud passage: clean notes by the leftover, clipped notes by third-octave level. | `verify/memory.py`, `verify/q2bias.py` recover | DESIGN.md "What a loud note leaves behind" |
| Offsets at their sheets' maxima in the registered builders. | `spice/netlist.py` offsets, `spice/power.py` offset= | 10 mV, 1 uA / 0.2 uA, 3.5 mV |
| No capacitor's leakage at 70 C puts more than a third of the limit, 2.89 mV, on the speaker, standing or at a turn of Clip's switch (12-27). | `verify/film_leak.py`, all twelve positions | every capacitor at its sheet's bound, one at a time; CPG two 100 uF low-leakage electrolytics back to back, 5.92 mV before |
| Every op-amp stage 45 degrees of phase margin or more, strays counted (12-25). | `verify/stageloop.py`, also `--rectifier`; design.LOOP, IN Cpi; GAIN_AFTER Rout, Rfb, Cfb | 22 pF x 7, 10 pF, 15 pF; 100 ohm, 1k, 220 pF at the follower into Clip's pad; least 50.7 degrees (the follower into Clip's pad); 25 of 25 pass on all twelve positions, both rectifiers with a diode conducting too |
