# Rickhouse hardware

Rickhouse is designed as a circuit you could build: J201 JFET gain stages, LEDs and op-amps in the preamp, and an LM3886 class AB
power amplifier. No valves, no class D. Every value lives in [`design.py`](design.py); [`netlist.py`](netlist.py) builds the
ngspice netlist from it, with every knob as a parameter. The plug-in will be a simulation of exactly this netlist.
There is no real-time engine yet, so nothing here has been measured on one; turning the knobs while playing is a gate for the first
release that has one.

Status: **in design** (branch `design`). Numbers below are measured on the netlist in ngspice-47 unless marked otherwise; the
measurement scripts are in [`verify/`](verify/) and [`../tools/`](../tools/).

## Signal path

1. **Guitar and input.** The input is designed around a Telecaster bridge pickup (Fender lists 3.6-4.1 H and 6.6-7.75 kOhm for its
   vintage-style Tele bridge pickups; winding capacitance 160 pF, measured by H. Lemme). With the guitar's own 250k volume and
   tone pots on 10, the pickup, cable and amp resonance is already damped: the whole amp puts it at 2437 Hz, +1.22 dB over 200 Hz
   (DESIGN.md, "Input"; measured with the jack at 1.5 MOhm and 110 pF, before the load below), and it stays broad (peak at most
   2-3 dB) from 200 to 600 pF of cable ([`verify/input_tune.py`](verify/input_tune.py), on the earlier input).
   **The load at the jack** (2026-12-15) is the recording interface's Hi-Z input, the one every DI and judgement of this amp went
   through: 1.82 MOhm to ground, which with the follower's 2.2 MOhm bias is 996k, and a C0G that is provisional at 48 pF in all (33 pF at the jack, 15 pF behind the 390 Ohm), the
   minimax over the interface's unpublished 0-100 pF. Against the interface at 1 MOhm with any capacitance in that range, the Tele's
   resonance stays within 0.5 % and 0.23 dB, a humbucker's within 3.0 % and 0.14 dB. When the interface's capacitance is measured,
   the C0G becomes that figure less the layout's 5 pF (DESIGN.md, "Input").
   **The input follower** (2026-12-14; DESIGN.md, "Input"): a 100 nF polypropylene film couples the jack into the follower's input
   node, which has 2.2 MOhm to the 2.18 V gate reference; RPI (390 Ohm) runs from there to the + input of an OPA1655 follower on
   the +-15 V rails, and the follower drives Q1's gate DC-coupled through 100 Ohm. There is no capacitor at the gate, so a hot
   pick's gate current comes from the op-amp and charges nothing. (Before, the 100 nF fed the gate through a 10k stopper; the gate
   current charged it, and Q1's bias took 0.22 s to recover after every hot pick, so the harder pick came out quieter.) A guarded
   clamp protects the op-amp: a BAV199 pair, antiparallel, between the input node and a guard node fed from the follower's output
   through 1k, a BAV99 from the guard to +-15 V, and a 10 V zener that keeps the guard under the follower's input range (without it a
   source left plugged in could hold the input shut); 100 Ohm at the jack limits the current of a fault; while playing, the guard copies the input, so the BAV199 carries nothing.
   RPI 390 Ohm is the smallest standard value that keeps the op-amp's input at or under half its 10 mA absolute maximum in every
   steady fault (4.68 mA with 18 V at the jack). **Rated input: 2.5 V peak at the jack** (a hot bridge humbucker played hard is
   about 1.7 V; the hardest picks here reach 2.24 V at +12 dB over natural). Inside the rating nothing charges; above it, Q1's
   junction stays the soft limiter.
2. **Q1** (J201): gate biased at 2.18 V from a 22 V rail, 12k of unbypassed source resistance (+ 2.2k bypassed), 68k drain: about
   14 dB of gain with room for about 2 V peaks at the jack, so the first stage only rounds the hardest picks.
3. **Tone stack**, driven by a follower through 15k: a plain two-knob stack (Treble 100k, Bass 25k as a rheostat, each with a taper of its own, see Pots; slope 39k,
   330 pF, 680 nF, 68 nF, 2.7k fixed middle). It sits ahead of all the clipping, so Bass also thickens the breakup.
4. **Gain** (a dual-gang 10k linear pot: its first section, the wiper loaded with 1.74k, ahead of Q2; its second after the stagger's amplifier; together an audio law. DESIGN.md, "The Gain knob's second section follows Q2") into **Q2** (J201, 82k drain, 590 Ohm of source resistance to a node
   that a follower holds through 150 Ohm and 3.9 uF; one bias trimmer, which has to be set: DESIGN.md, "J201 parts and Q2's bias").
   Q2's gate is driven by an OPA1655 follower through 100 Ohm, DC-coupled; the 47 nF / 180k coupling sits at the follower's input
   (2026-12-15; DESIGN.md, "Q2's gate: a follower"). Before, the gate's forward current on hard picks charged the 47 nF and folded
   the stage's gain for 0.2-0.4 s after every hard attack; now the conduction is memoryless, and Q2's bias and clipping are as they
   were (H2 and H3 within 0.1 dB at Gain 3-10). Then the stagger (15 nF into 18.7k / 29.4k to ground: with Q2's source impedance a
   first-order cut near 85 Hz, so low notes break up tight) into a buffer that taps the 48.1k at 0.611 and makes it up (non-inverting,
   1 + 4.64k / 10.0k = 1.464), so its input stays inside the OPA2134's range at +24 dB over natural (2026-12-15; DESIGN.md, "B3:
   the stagger's tap"; it was 1k / 47k into a follower), then Gain's second section (22 uF bipolar, the pot, the spare half of the infrasonic
   stage's OPA2140 as its follower), into the Clip stage.
5. **Clip** (see below): a pad ahead of a J201 pair and its exact inverse with LEDs in the feedback after it, on a stepped switch.
6. **Shade** (see below): an inverting summer that subtracts a 2-5 kHz band-pass of the signal through a J201 working as a voltage-
   controlled resistor, steered by an envelope of the picking.
7. **Reverb send and return, Master.** The driver: a 13.7k / 7.5k divider into an OPA2134 half built as a Sallen-Key high-pass (second-order Butterworth at 150 Hz: 10 nF x 2, 68.1k from
   the caps' junction to its inverting input, 158k from its + input to ground), whose feedback (3.32k; 1.0k and 100 nF to ground) lifts the highs by 12.7 dB; then 47 Ohm and the tank's input coil. The recovery, an OPA1655
   (110 Ohm; 8.45k || 2.7 nF, then 35.7k || 12 nF), lifts the lows by as much against what the send and the coil do, so that the wet's tone is flat to the tank's own. The Reverb pot (dual 10k linear): one gang divides, the other, behind 499 Ohm, shorts the return once more as the knob
   reaches 0. Wet (into 5.76k) and dry (into 10k) meet in an inverting mixer with 5.76k of feedback. Then the Master (dual 10k linear, 511 Ohm above each gang, 1.8k and 120k on the wipers), with an OPA1655 (909 Ohm / 1.24k)
   between its two gangs that gives back the 4.8 dB the mixer runs lower.
   - How loud (2026-12-25; DESIGN.md, "Reverb: how loud"): the wet lies 11.7 and 7.2 dB under the dry at Reverb 3 and 5 and 1.7 dB over it at 10, on the four recordings. With +12 dB playing at Gain 10 / Reverb 10 neither the recovery nor the mixer clips.
   - The coil (DESIGN.md, "Reverb send"): a voltage-driven coil draws its largest current on the low notes, hence the high-pass. The hardest sustained note gives it 6.8 ampere-turns (175 Hz). The maker's 3.4 to 3.5 are a nominal
     drive, a magnetic operating level rather than a wire rating; the send is checked once on the bench against the bought tank's saturation onset, by the rule in DESIGN.md.
   - **On the bench, with the bought tank, before the amp is used** (DESIGN.md, "Other bench checks on the bought tank"): the input coil reads about 58 Ohm; at Gain and Reverb 10 a held note on each of the tank's strongest
     resonances leaves the recovery's and the mixer's outputs unclipped (the recovery is designed with 0.8 dB to spare there, no more); and no howl: tank mounted as it will stay, cabinet in its place, Reverb 10, Gain and Master
     up to the loudest setting in use, strings damped, only hiss. If one of the last two fails, raise the 110 Ohm; for howl, mount the tank softer or farther from the speaker first.
   - Reverb 10 raises the hiss 2.5 dB(A) over the dry floor, Reverb 5 0.4; the first depends on that bench step.
8. **Power driver:** a J201 long-tailed pair on the regulated rails: 6.8k drains from the +22 V JFET rail, 36.8k + 562 Ohm tail (100 uF to ground between them) to the -15 V
   op-amp rail (0.41 mA). Until 2026-12-09 the drains came from the sagged + rail (220 Ohm / 470 uF) and the tail went to the sagged
   - rail; the pair's single-ended output then followed the rails, and SPICE showed a 10-20 Hz swing at the speaker after every note
   (10-13 dB under the playing, up to 2.9 V peak), even at Sag 2, the default then. Sag now takes current out of this pair's tail (item 11).
   The pair's coupling caps are 10 nF into it (1M) and 0.47 uF out of it (22k), corners of 15.9 and 15.4 Hz (2026-12-10; they were
   larger). At the hottest settings the stages ahead clip asymmetrically and leave a slow offset when a note stops; the saturated
   pair turns that offset into a duty-cycle shift, which a large output cap stored and the LM3886 delivered as a 1-3 Hz swing at the
   speaker (SPICE: -24 dB re the playing after a low E, -18 dB after an E chord, at Gain / Master / Treble / Bass / Sag 10). The
   smaller caps take that to -57 / -44 dB there, and to -68 dB or lower at Gain 5 / Master 6, Sag 10 alone and Gain 10 + Bass 10. The cost,
   the same at every knob setting (SPICE AC, pickup to speaker): -1.5 dB at 31.5 Hz, -0.9 dB at 41 Hz, -0.4 dB at 62 Hz, -0.25 dB at
   82 Hz, under 0.15 dB from 110 Hz up. Bass 10 against 1 kHz: +0.1 / +3.7 / +6.3 dB at 41 / 62 / 82 Hz (was +1.0 / +4.2 / +6.5).
   Those figures are for the circuit without the infrasonic stage below; since 2026-12-16 the output cap is that stage's first
   capacitor.
   **Infrasonic stage** (2026-12-15, ruled 2026-12-16; DESIGN.md, "The infrasonic stage ahead of the power amp"): hard playing at
   the hot corner rectifies in the clipping stages, and the even-order product lands below 20 Hz, inside the band any coupling cap
   must pass: through the first-order coupling (470 nF into 22k, 15 Hz) it put 3.7-5.1 V per pick below 20 Hz on the speaker at
   hot +12, against the family's 2.25 V bar. Between the pair and the LM3886 there is now a unity-gain Sallen-Key high-pass on an
   OPA2140 half, second-order at 37 Hz, Q 1.2, which makes up for what Q2's small bypass takes there: 330 nF polypropylene from the pair's output (its first capacitor), 820 nF
   polypropylene to the op-amp's + input, 22.1k from there to ground (so the pair's load is as before), 3.09k from the caps' junction
   to the op-amp's output. At hot +12 the speaker gets 0.84-1.66 V per pick below 20 Hz (limit 2.25). Against the values before 2026-12-27: -3.2 dB in the 20 Hz third, -0.23 at 40 Hz, +0.001 at 63 Hz, within 0.01 dB from there to 20 kHz; hiss unchanged (+0.00 dB(A) at Gain 5 / Master 6, G10 M10 and the hot corner). The op-amp drives the LM3886's input through
   20k (was 1k) with 68 pF C0G, so the input filter's corner stays near 117 kHz, and the chip's + input again sees the same DC
   resistance as its 20k feedback resistor: worst-case speaker DC stays about 17.5 mV (about 35 mV with 1k). The same op-amp is
   also the output coil's correction (item 9), as a shelving non-inverting stage: RPHF 604 ohm from its output to its inverting input,
   RPHG 51.1k + CPHG 1.2 nF C0G from there to ground, +0.10 dB above its 2.6 kHz corner and unity below it; what 3.09k feeds back to Q4's drain adds the other 0.07 dB that the coil's correction needs.
   **The LM3886 is the declared power clipper** (DESIGN.md, "The LM3886 is a declared clipper"): its rails are the power section's
   breakup by design. The stage and the shelf move that breakup: the lowest Master at which the chip
   touches its limit on the playing set goes from 6.21 / 5.59 / 4.88 at Gain 6 / 8 / 10 to 5.82 / 5.23 / 4.45, about 0.4 of a
   Master unit earlier (0.19-0.31 from the stage, 0.14-0.20 from the shelf's overshoot on clipped edges). With the stage, loudness,
   pdl, squash and sustain all stay inside their audible thresholds; adding the coil and the shelf to it moves loudness by 0.00 to
   -0.07 LU, and pdl, squash and sustain within 0.02 dB (dB/s).
9. **LM3886**, non-inverting, gain 21, with current feedback from a 0.22 Ohm 1 % sense resistor in the speaker's return: an output
   resistance of about 4.6 Ohm (4.66 Ohm at the jack from 62 Hz to 1 kHz with the output network, 5.07 at 8 kHz, 5.28 at 10 kHz),
   so the speaker's resonance still lifts its region (+3.1 dB at 112 Hz against a resistive load) and blooms, without the +5 dB
   bump 0.47 Ohm gave.
   Zobel 10 Ohm + 470 nF, at the chip's pin.
   **Mounting the chip:** its metal tab is at the negative rail, about -28 V. Mica washer, compound on both faces, an insulating bush so that the screw cannot touch the tab, and the
   heatsink joined to the chassis and so to mains earth. **Before the first power-up, measure with an ohmmeter between the tab and the heatsink: it has to read open** (over 1 MOhm).
   If it does not, find the short before switching on.
   **Setting Q2's trimmer, before you play:** the amp doesn't sound right until this is done. No guitar plugged in, switched on for about five minutes at room temperature. Turn the 25-turn trimmer (TQ2) until the test point TP2 reads 11.2 V to ground on a
   10 megohm meter, give or take 0.1 V. (The point sits at 11.3 V; the meter itself takes the last 0.1 V. A 1 megohm meter reads 10.5 V at the same setting.) It is set once, and again if Q2 is ever replaced. Not set, the amp is safe but quieter: by a few tenths of a dB with some J201s, close to silent with others, and it distorts even at low Gain.
   **Setting the offset trimmer:** no guitar, Master at 0, speaker connected, 20 minutes switched on in silence at room temperature. Read the DC across the speaker terminals on a meter's millivolt range
   and turn the trimmer to under 0.5 mV either way. It is set once.
   **Output network** (2026-12-16; DESIGN.md, "The output network"): a Jantzen 000-0060 air-core coil (30 uH, 0.040 Ohm, 14 AWG)
   with 10 Ohm 5 W across it, between the speaker switch and the jack. The current feedback takes its foot from the sense resistor,
   so a low or capacitive load raises the feedback fraction: without the network the noise gain fell to 7.0 into 2 Ohm, 1.0 into a
   short and 1.4-7.2 at MHz into 100 nF of cable, against the data sheet's "stable at a closed-loop gain of 10 or greater". Above
   the audio band the coil takes the load current, and the current feedback's share with it, down whatever is plugged in: every
   load from a short to 100 nF of cable holds a noise gain of 10 or more, at the sheet's 2 MHz minimum gain-bandwidth with the coil
   at -3 % (least 10.50, a short), with a phase margin of 60.8 degrees or more (the chip's own output resistance at 0.2, 1 and 3 Ohm; the sheet gives none). Into its own speaker the coil and its correction
   ahead of the chip (the shelf in item 8) hold the response within 0.05 dB of the circuit without them from 62 Hz to 10 kHz; hiss
   unchanged. Any air-core coil of 29-33 uH, 0.035-0.050 Ohm, wire 1.4 mm (15 AWG) or heavier substitutes; not an iron or ferrite
   core, which saturates at the chip's current limit.
   **The top octave is voiced with the amp's own speaker.** The current feedback makes the output follow the speaker's impedance, which rises with its voice coil's
   inductance, and the coil and shelf were set on that load. Another speaker, a load box or a resistor gives a different top octave; that is not a fault.
   **Mute hold:** the LM3886's mute pin (pin 8) gets its current through 10k from a BC856B follower whose base sits on a 1M / 10 uF
   delay fed from a small negative supply rectified straight off the secondary (two 1N4007, 4.7 uF / 10k), so the part stays muted
   until about 3 s after power-on, re-mutes within a cycle of a mains dropout, and mutes before its rails collapse at power-off
   (pin 8 needs 0.5 mA to un-mute; the data sheet's RM <= (|VEE| - 2.6 V) / I8).
   **Speaker switch:** the family's speaker switch: two Infineon IRLB4030 MOSFETs back to back (common source) in the speaker's
   hot lead, floated by a Vishay VOM1271 photovoltaic driver, with a Vishay SMBJ33CA across them for the inductive break. It sits
   after the Zobel and the voltage-feedback take-off, so the global feedback is taken before the switch, and the 0.22 Ohm sense
   resistor stays in the speaker's return, so the current-feedback loop never passes through it. The VOM1271's LED is fed from
   C_RES+ through 1.5k 1 W (14.9-18.5 mA over +-10 % mains) and sunk by a BC846B Darlington. A 22k / 47 uF bipolar
   filter on the LM3886's output feeds two BC846B (the positive one with a 1N4148 in its emitter; the negative one common-base)
   that pull the Darlington's base down and open the switch when the output carries DC. The Darlington is fed from C_RES+ through 432k / 2.2 uF film and 392k.
   At power-on one more BC846B, driven from the regulated +15 V rail through 0.47 uF film and 1M, holds the Darlington's base down:
   the switch closes about 0.9 s after power-on, inside the mute hold (DESIGN.md "The protection at 70 C, and when the speaker
   switch closes"). Every transistor is a 65 V part (BC846B, BC856B) that leaks 0.12 uA at most at 70 C.
   **Short detector** (2026-12-16; [`spice/short_detect.py`](spice/short_detect.py), DESIGN.md "The short detector, latched"):
   it opens the switch when current flows in the speaker's return (the sense resistor) while the jack's hot terminal stays near
   ground, and holds it open until the power is cycled. An OPA2134 makes +4 and -4.02 times the sense resistor's voltage; two
   BC846B legs (each base through 47k with 47 nF, 2.2 ms) conduct from 1.1-1.4 A of return current (70-0 C); a veto (two more
   BC846B, the hot terminal through 18k summed with the sense through 8.2k) holds them off while |v(jack)| > 1.9 Ohm x |I| + 2.0 V,
   so a load above 1.9 Ohm never trips it, whatever the current. The legs empty the turn-on delay's capacitor through 470 Ohm, so
   that capacitor is also the detector's integrator (hot playing takes at most 1.43 uC of it in any 100 ms, against 30-40 uC to trip;
   a short, 10-18 mA continuously). A latch (two BC846B, fed from 10 uF charged from C_RES+ through 470k, 68k across it)
   then holds the delay node down. A short at the jack trips 4.4 ms after the mute releases, or 5.9 ms after it appears while
   playing hot; the chip takes 0.73-0.89 J once, and the switch opens inside the IRLB4030s' safe operating area (**old MOSFET, void**: the times and
   the safe operating area are measured again when the CSD19536KCS goes in). It latches rather
   than retries because each retry would close the switch into a live short, outside that area; every closing is at power-on, while
   the amp is muted. The latch releases from 7 s after the mains is switched off (still latched at 5 s).
   Do not plug or unplug the speaker while playing. If the amp goes silent after a short, switch it off for half a minute.
   (A plug's tip crossing the sleeve contact for more than about 6 ms while the amp is playing latches it off; a quick or idle plug
   does nothing.)
   The speaker output floats (neither terminal is chassis): connect it only to a speaker or an isolated load.
   **A short from the hot terminal to chassis** bypasses the sense resistor, so the detector does not see it. It is covered by the
   chip's own protection: the LM3886 cycles on its thermal shutdown (165 / 155 C), and at 132 V mains the coil (1.7 W at most), the
   10 Ohm across it (1.9 W), the switch (0.31 W) and the wiring stay inside their ratings indefinitely. The wiring then carries up
   to about 6.5 A rms, so wire the chip to the jack in 18 AWG (1 mm^2) or heavier and use a speaker jack rated 7 A or more.
   **Speakers: 8 ohm or more. Not 4 ohm** (DESIGN.md, "Power, and which speakers"). Mark the jack "8 ohm minimum".
   **Power into 8 ohm** under 1 % distortion: 23 to 37 W from 108 to 132 V mains; 30 W at 120 V. Sag does not change the power section; it lowers what the driver sends it.
   **Heatsink:** Alutronic PR 163, 100 mm, or another of 0.9 C/W or less at 30 W, with its fins vertical and outside the box.
10. **Speaker:** an electrical model of a Jensen C12N 8 Ohm from Jensen's Thiele-Small sheet (Re 6.05 Ohm, fs 113 Hz, Qms 7.52, Qes 1.18,
    Le 0.9 mH; the voice-coil inductance split as 0.5 mH + 1 mH || 20 Ohm, an assumption).
11. **Supply:** a 2 x 20 VAC toroid, bridge, 10 mF reservoirs (about +-27 V), wired straight to 4.7 mF at the LM3886. The preamp runs from regulated rails (+22 V for the JFETs, +-15 V for the op-amps).
    The +22 V rail has its own charge-pump doubler tap on the secondary and an LT3014B, then 100 Ohm / 1000 uF (see Regulators).
    **Sag** (2026-12-24; DESIGN.md, "Sag") does what a tired supply does, without heat: the more current the speaker draws, the lower the ceiling the amp clips at. A quad op-amp (OPA4140) reads the speaker's
    current at the 0.22 Ohm sense resistor, rectifies it (two BAV199 halves), smooths it in 79 ms (120k, 2 x 0.33 uF) and, through the Sag pot and 18.7k, takes that much current out of the driver pair's tail.
    The pair is what clips first, so its ceiling falls with the playing and comes back in the same 79 ms. At Sag 0 the last amplifier stands at 0 V. The pot is an ordinary 10k linear one; the 47.5k across its end and
    the 18.7k give the bend that makes the quarters even. If the pot's track breaks, the amp gets quieter; it does not stop. The quad's fourth amplifier is wired as a follower to ground.
    **Mains side** (120 V; [`mains_side.py`](verify/mains_side.py)): an IEC inlet with a protective-earth pin, its earth wire bolted to the chassis by itself, before anything else on that
    bolt; F1, a T6.3A slow-blow fuse, in the live wire ahead of everything; a double-pole switch; a one-time thermal cutoff clamped to the transformer, in the live wire; the toroid's two primaries in
    parallel. F2 and F3, T4A slow-blow, sit in the two outer secondary leads ahead of the bridge and of the doubler's tap: a shorted reservoir or bridge diode opens them, not F1. The hardest switch-on takes at most 31 % of what
    melts a fuse, which it stands some 5,400 times: once a day for 14 years. If the amp is dead and all three fuses are whole, the cutoff has opened. Hours at full level into a 4 Ohm speaker by mistake can do that: it is safe, but the part has to be replaced. Find the cause first, then crimp in a new one; a
    soldering iron would open it.
    That rests on 1.79 Ohm for the primaries in parallel, worked out from another transformer's sheet. **Before the first power-up, measure the AS-2220's:** at 1.5 Ohm or more F1 is right.
    Below that, do not fit a larger fuse by guess; work the bound out again with `mains_side.py`.
    Insulate every mains joint, and have the mains side checked by someone qualified before you plug it in.
12. **Grounding (star):** the transformer's center tap, the bridge's reservoirs, C_LOC, the doubler's diode and capacitor, and the
    regulators' grounds form one power ground, wired to the star point by a single wire; the preamp's signal ground, the speaker
    return and the Zobel go to the star point by their own wires. The charging pulses then circulate between the center tap and the
    reservoirs and never cross a wire the signal shares. Never take the center tap to the signal ground: in SPICE
    ([`supply_hum.py`](verify/supply_hum.py), a 10 mOhm + 100 nH star wire, Gain / Master / Treble / Bass 10, idle) that raises the hum
    at the speaker from -85.6 to -47.1 dBV (120 Hz -54.9 dBV, the pulse hash above 180 Hz -69.4 dBV).

## Clip

Clip is the family's character knob: a subtle texture control that keeps the amount of distortion the same and does more with Gain up. From 0 to 2 it hardly changes the sound yet; above that the change grows. The amount of distortion stays about the same around the default Master; with Master well below it the upper positions add a little. It holds the loudness while it hands the distortion from the J201 pair's soft squash to LED clipping. Rickhouse does it with fixed parts on a 12-position, 7-deck
rotary switch (0.1 % resistors, below), no controller and no pots in the Clip path (DESIGN.md, "Clip: one string set, two ceilings").

**The knob can tick when it is turned while a chord rings.** The switch joins two positions before it leaves the first, so the note never drops out, but the level inside the stage moves in steps of up to 2.75 dB and is
put back by another deck, and no switch moves all its decks at the same instant. Turned with nothing playing it is silent.

- **The pad (deck A):** a resistor ladder in series into R0 = 3.32k ahead of the J201 long-tailed pair (47k drains, 55.2k + 787 Ohm tail, 100 uF to ground between them, to -15 V; output from drain 1 through
  301k / 100k). It pads the pair by 0.2, 0.3, 0.7, 2.3, 5.0, 7.8, 10.5, 13.3, 16.0, 18.7 and 21.4 dB at positions 1 to 11, so the pair squashes less and less.
- **The drive (deck C):** a non-inverting OPA2134 stage over 1k, 2.7, 5.4, 7.5, 7.9, 7.8, 7.4, 5.8, 4.4, 3.3, 2.4 and 1.8 dB at positions 1 to 11. It brings the pair's signal to the level where the strings clip it: most at the
  shallow positions, where the pair still squashes.
- **The share stage (deck B):** a non-inverting stage with R0s = 1.00k to ground and the pad's ladder scaled by R0s / R0 as its feedback, so its gain is the exact inverse of the pad. Across the feedback sit the strings:
  one red LED on the output's negative swing, one red LED and two 1N4148 on its positive. They carry the share of the restored signal the pad took: nothing at Clip 0, most of it at Clip 11. The two halves clip at
  different levels, so both are heard. The ladder is low (10.8k at most) because the LEDs' junction capacitance lies across it.
- **The first ceiling:** 1k into two red LEDs and a 1N4148, each way. It rounds what the strings let through, on both halves.
- **Deck D and the makeup:** deck D hangs straight on the first ceiling, over 10.0k on a 2.2 uF capacitor, and takes the drive off again; a stage of 2.21 (1.21k over 1k) follows. A clean signal is at unity at every position,
  but for a trim of 0.0 to -1.0 dB that holds the loudness.
- **The second ceiling:** 1k into two red LEDs and two 1N4148 up, three red LEDs down, about the pair's own swing, then a follower into Shade. This is the one Clip 0 plays into.
- **Five small parts keep the switch's wires from upsetting the two op-amps,** and all five sit on the main board right at them. At the drive: 47 ohm from the op-amp's output to the line that goes to the switch, and 470 pF from the output pin itself to the - input. At the share stage:
  47 pF from the output to the - input, and 220 ohm with 3.3 nF in series between the two inputs. All capacitors C0G. Leave none of them out: the amp would still play, but it could ring far above the audio band.
- **Check each of the 11 red LEDs before you solder it:** the plus of a 5 V supply to its cathode, its anode through a multimeter on DC volts (10M input) to the minus, in the dark. It should read 0 and must read under 20 mV. The data
  sheet promises no leakage figure, and an LED that leaks takes level from soft notes at the deep positions.
- **Try the Clip switch at its stop before you wire it:** at 11 only the stop keeps the contact from the next lug, which is position 0. Turn to 11, press the knob on against the stop, and measure on every deck from the common lug to 0's: it has to stay open.
  In the finished amp you'd hear it as a tick, or as Clip 0's sound, when you push the knob on past 11.
- **Keep light off the LEDs:** they are light sensors too. The case is closed, and an indicator lamp, if you add one, must not shine on them.
- **The three parts at the pair's follower** (100 Ohm, 1k, 220 pF) sit at the op-amp: the 100 Ohm between its output pin and the lead to deck A, the 1k from the lead's side of it back to the inverting input, the 220 pF from the output pin to the same input. With them the lead may have up to 600 pF (checked), far more than its length in the case gives.
- **DC:** 22 uF under both 1k legs and the 2.2 uF under deck D keep every op-amp's offset off the switch.
- **Why a switch:** the pad and its inverse must match. With an ordinary dual-gang pot (gangs tracking within 10-20 %) the level at
  deep settings moves by up to 0.8-1.6 dB on its own; the switch's 0.1 % resistors keep it to about 0.02 dB.
- **Every resistor on the Clip switch, and the five fixed ones it works against, is a 0.1 % part (49 in all). Don't swap any of them for 1 %.** They are the 44 of decks A to D, R0 (3.32k), R0s and Rg (1.00k each), the first ceiling's 1.00k and
  deck D's 10.0k. What Clip promises is that the amount of distortion stays the same while its character changes, and that rests on these ratios alone: with 1 % parts the amount can move by twice what the design allows between one position and
  another, on some amps and not on others, and nothing you could trim would bring it back. One wrong resistor also upsets every position beyond it on its deck, for each deck is one chain. They are 0805 thin film, 25 ppm/C: Yageo RT0805BRD07
  (the value and an L follow: RT0805BRD07732RL is 732 ohm) or Vishay TNPW0805 e3, B tolerance, E temperature coefficient. Both makers' sheets offer every value here at 0.1 %. Measure each before it goes in: they carry almost the same marking as 1 % parts, or none.
- **Six decks for four jobs, so that no single open contact or broken wire at the Clip switch makes the amp louder.** The drive (C) and the share stage (B) each run on two decks, and each of those decks has its own wires from the ladders' board:
  one to every lug, one to its common. Don't run jumpers from deck to deck: then one broken wire would cut off both decks, and the amp would jump up by as much as 21 dB on quiet playing. Every common, on A to D, goes to its ladder's far end (the end with 11 on A and B, with 4 on C and D).
  From both ends of each ladder two leads go to the main board, each from its own pad to its own pad. With one contact or wire open B and C play on as before; A and D drop to the whole ladder, Clip 11's pad or Clip 4's divider, which is quieter or the same (`verify/clip_lost.py wires` opens all 1,200, one at a time).
  Losing both contacts of B, or both of C, or both leads at one end, does make the amp louder: B by up to 21 dB on quiet playing with the contacts, B by up to 18 dB and C by up to 21 dB at any position with the leads.
  That takes two faults at once, and the resistance table below, read with the power off, finds the first one.
- **A sudden drop in level at one Clip position means a dirty or worn contact.** It can come and go with a click. Clean the switch, or use another position until then.
- **Measure the switch before the ladders' board is connected to the main board,** with the power off. The table is what a multimeter reads, in ohms, from a ladder's near end (its lug 0) to a deck's common.
  1. Leave the commons' wires off the ladders' board. For every one of the six decks (B and C have two), hold one probe on the ladder's near end and the other on the free end of that deck's common wire, and turn through all twelve positions. No reading at a position: that lug's wire or contact is open. A reading from
     another line: two wires are swapped. Checking both decks of a pair together would hide a missing wire, because the other deck carries on.
  2. Solder the commons' wires to the far ends and measure from near end to far end at every position: the same values again.
  3. The leads to the main board: solder them at the ladders' board and measure each one, from its loose end to the ladder's end, before its other end goes in. Two that are soldered at both ends hide each other's fault. The same goes for the commons in step 2.
     So tug every one of these wires once it is in.

  | Clip | deck A | deck B | deck C | deck D |
  |---|---|---|---|---|
  | 0 | 0 | 0 | 0 | 0 |
  | 1 | 73.2 | 21.5 | 368.2 | 4,034 |
  | 2 | 99.3 | 29.9 | 871.9 | 9,588 |
  | 3 | 299.3 | 89.0 | 1,384 | 15,328 |
  | 4 | 1,031 | 309.9 | 1,495 | 16,978 |
  | 5 | 2,611 | 785.0 | 1,453 | 16,729 |
  | 6 | 4,821 | 1,450 | 1,332 | 15,519 |
  | 7 | 7,831 | 2,359 | 958.5 | 11,408 |
  | 8 | 11,951 | 3,599 | 661.9 | 8,118 |
  | 9 | 17,571 | 5,289 | 456.9 | 5,858 |
  | 10 | 25,251 | 7,609 | 320.7 | 4,358 |
  | 11 | 35,751 | 10,769 | 232.0 | 3,400 |

  The resistors are 0.1 %, so the reading is as good as your meter. The two closest values on one deck, D's 3 and 6, are 1.2 % apart: use a meter that is good to 0.5 % (or compare the two readings with each other, 6 is the higher). At 0 it reads the leads, some tenths of an ohm.
- **The ladders sit on a small board of their own at the switch,** with the 44 resistors. No wire from it to a lug may be longer than 10 cm, no lead to the main board longer than 15. Longer wires cost a little treble at the top of Clip, nothing else. No ground plane or ground trace under the ladders of decks B and C: their joints and the wires on them hang on an op-amp's inverting input.
  `verify/clip_wiring.py` and `verify/stageloop.py` count 10 pF of copper at every joint, 5 pF for a lug, 2 pF for a pad and 1 pF for every centimeter of wire; the op-amps' loops keep their margin at one and a half times these lengths too. The five fixed resistors stay on the main board at their op-amps. The switch's contacts (50 milliohm at the end of their life) and the wires don't matter, even at the 8.45 ohm: each
  works against 1k or more, where 0.1 % is a whole ohm.

## Shade

Shade dims the 2-5 kHz band only while you pick hard. Psychoacoustic sharpness (Zwicker & Fastl; DIN 45692) weights exactly
that region, and a Telecaster bridge pickup's attack is concentrated there.

- **The cut:** an inverting summer subtracts a band-pass of the signal (multiple-feedback, center 3.16 kHz, Q 1: -3 dB at about
  2 and 5 kHz) through a J201 working as a voltage-controlled resistor into the summing junction. With the JFET pinched off nothing
  is subtracted. Its gate gets half its drain voltage through two 1M resistors (the standard linearization), and 680 Ohm in series keeps
  the full cut nearly the same from one JFET to the next.
- **The knob:** Shade is a 2k linear pot, with 1.5k from its wiper to its top for even steps, that sets how much of the band reaches the JFET, so Shade 0 is exactly off and Shade
  10 allows up to about 10 dB of cut at 3.2 kHz when the JFET is fully on.
- **The control:** a side chain from the summer's own output, after the cut (2026-12-23; DESIGN.md, "Shade reads its own output"): a high-pass at
  about 3.9 kHz (10 nF into 10.7k in parallel with the rectifier's 10k and 20k), a precision full-wave rectifier (gain 17, its output limited by a
  red LED and a 1N4148), a peak detector (2.2 ms attack, 30 ms release) and an offset stage whose trimmer rests the JFET just
  below its own pinch-off. The harder
  the band pushes, the more is held back, and it can flatten the band but never turn it down as you play harder.

## Models

[`spice/models.lib`](spice/models.lib): the family's measured J201 card, J201MX (the onsemi/Fairchild vendor card's beta, threshold,
junctions and capacitances, with a soft cutoff and the knee of the output curves in Vishay's J/SST201 sheet; DESIGN.md, "J201 parts"), the Vishay TLHR5400 LED fitted to its data sheet's
I-V curve (IS 2.5e-16, N 2, RS 12 Ohm; it replaced a generic red-LED card whose N 3.63 made the knee too soft), widely circulated
1N4148, 1N4007, 2N3904 and 2N3906 cards, and
data-sheet macromodels of the OPA2134 and LM3886 (gain-bandwidth, slew rate, open-loop gain, output swing inside the live supply
pins, voltage noise as an equivalent resistor, supply current drawn from the rail on each half-cycle).

## Parts list (one amp)

Every J201 is measured before it is fitted and used only inside the accept window (DESIGN.md, "J201 parts and Q2's bias"). The same two readings pick the pairs' halves and set Shade's rest trimmer: 2 Vp - 0.1 V at the offset stage's output, no signal.

**How to order, where a line does not say otherwise** (a corner check in DESIGN.md that names a tighter one has priority): resistors 1 % metal film, 0.25 W, 100 ppm/C, but for the 49 of the Clip switch, which are 0.1 % thin film, 25 ppm/C, 0805 (Clip, above);
ceramic capacitors up to 10 nF C0G, 5 %, 50 V; film capacitors 10 %, 63 V, polyester, except where polypropylene is named; the two polypropylene films of the
infrasonic stage (330 nF, 820 nF) 5 %, for the 37 Hz corner rests on them; electrolytics 20 %, by the type named in the table (all Nichicon; UKL, UES and LLS are 85 C types, UPW 105 C), and where the type is UKL nothing that leaks more than its 0.002 CV: that leakage decides what a turn of Clip puts on the speaker when the amp is hot;
regulator and rail bypasses X7R, 10 %, at least three times the voltage across them.

**Gangs:** no pot's two sections have to cancel each other. Gain, Master and Reverb multiply their sections, so a tracking error only moves the taper. The one pair of laws that must cancel is Clip's pad and its inverse, and those are fixed 0.1 % resistors on a switch.

**J201, first choice:** onsemi MMBFJ201 (SOT-23), the maker whose typical figures the netlist uses. Any J201 that passes the accept window will do.
**Buy 30 J201s in one bag.** The amp needs seven: two pairs and three single parts. With a wide spread assumed (no sheet states one), 30 parts give all seven in 96 bags of 100 ([`j201_bag.py`](verify/j201_bag.py)); 20 do in about two of three.
**Matching a pair:** take all readings with the same meter and the same two resistors, to 1 mV. Let the parts lie side by side for a few minutes first and don't hold them: a part 1 C warmer reads 2.5 mV off. Two parts
make a pair, for Clip or for the power driver, if their readings give Vp within 30 mV and beta within 6 %. The amp needs 40 mV and 10 %; the rest covers what an ordinary meter gets wrong.

**Treble and Bass** are Vishay P11A pots with special tapers, which the maker's sheet offers on request. Each has its own table, so they are two part numbers. The change each knob makes is then even over its travel.

| Knob (tenths of the electrical travel) | 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 10 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Treble, 100k: counterclockwise end to wiper, % of the total | 0 | 2.5 | 5.6 | 11.1 | 19.8 | 31.5 | 45.1 | 59.6 | 73.8 | 87.4 | 100 |
| Bass, 25k: counterclockwise end to wiper, % of the total | 0 | 3.0 | 6.4 | 10.6 | 15.7 | 22.0 | 30.0 | 40.5 | 54.5 | 73.5 | 100 |

Order Treble with its total within +-10 %, which the sheet also offers on request; for Bass the normal +-20 % is enough. **Measure both before you solder them in.** From end to end Treble has to read 90k to 110k, Bass 20k to 30k. Then from the counterclockwise end to the wiper, as a share of the pot's own reading from end to end: every value has to be within 3 % of the table's, and the readings rise without a step back. Don't use a part that misses this.

The other pots are stocked Taiwan Alpha RV16 (16 mm) parts, all of them linear (B, 40-60 % at mid-rotation).
The level knobs (Gain, Master, Reverb) are dual-gang linear pots wired as a cascade with resistors loading the wipers: an audio
law within 1.6 dB of the ideal 10 %-at-mid exponential from 25 % to 90 % rotation (-30.4 / -19.8 / -11.4 dB at 25 / 50 / 75 %). Drop-in upgrade for the level knobs: any
dual-gang 10k linear part with tighter tracking fits the same cascade. The obvious candidate is the Alps RK27 dual (RK27112 family): a distributor
listing gives 2 dB maximum gang error over -60..0 dB for the 10k log version (RK27112A00A5). A linear 10k RK27 dual and its own tracking
figure are not confirmed. Every knob rule
is checked at the tolerance band's ends and at +-20 % total resistance.

| Section | Parts |
|---|---|
| Input, Q1 | 1/4 in jack; 1.82M, 33 pF C0G (provisional: with the 15 pF, the interface's measured capacitance less 5 pF), 15 pF C0G (CBPI, from the input follower's + input to ground), 100 Ohm pulse-proof (RJS, e.g. Vishay CRCW1206-HP: 3.2 W for 10 us here, and its sheet, doc. 20043, page 5, allows more than 100 W for that long), 100 nF polypropylene film, 2.2M (to the gate reference); OPA1655 (input follower), 390 Ohm (RPI), 100 Ohm (to Q1's gate); guarded clamp: BAV199, BAV99, 1k (guard feed), 1N4148 and 10 V zener BZX84C10 in series (the guard's stop); J201; 68k, 12k, 2.2k, 47 uF / 35 V (UKL1V470MPD); reference 200k / 22k + 10 uF / 100 V (UKL2A100MPD) |
| Tone stack | OPA1655 (follower); 15k, 330 pF C0G 5 %, 39k, 680 nF and 68 nF polyester film, both 10 %, 2.7k; Treble 100k and Bass 25k (Vishay P11A, one module each, made to order with the tapers under Pots; Treble's total within +-10 %, on request, Bass's within +-20 %, the sheet's standard) |
| Gain, Q2 | OPA2134 half (follower); 220 uF / 25 V bipolar electrolytic (Nichicon UES1E221MHM) ahead of the pot; Gain dual 10k linear (Alpha RV16 dual B10K), section 1 with 1.74k on its wiper; 47 nF, 180k, 10 pF C0G (CG2F, from the gate follower's + input to ground); OPA1655 (Q2's gate follower), 100 Ohm (to the gate); J201; 82k, 590 Ohm, 3.9 uF / 63 V polyester film, 10 % (CS2B); Q2's bias: LM4040-10 (10 V shunt reference, C grade, SOT-23, e.g. TI LM4040C10IDBZR), 2.49k (its feed), trimmer 10k 25-turn cermet, 54.9k, 10.0k, 20.0k, 1 uF / 63 V film x 2, the fourth amplifier of Sag's OPA4140, 150 Ohm (the follower's output), 6.04k, 1N4148, 15k, 22 uF / 63 V (UKL1J220MPD, its + to ground); 15 nF polypropylene film, 18.7k / 29.4k (the stagger and its tap); OPA2134 half (non-inverting, x 1.464: 4.64k, 10.0k with 22 pF C0G across it); 22 uF / 35 V bipolar electrolytic (UES1V220MPM) into Gain's section 2; OPA2140 half (its follower), 100 Ohm, 1k and 220 pF C0G at it |
| Clip | J201 x 2 (alike, by your readings: Vp within 30 mV, beta within 6 %), 47k x 2, 55.2k, 787 Ohm, 100 uF / 25 V (UKL1E101MPD), 100 Ohm (the pair's gate, straight from the pad), 100 nF polypropylene film (the pair's drain to its divider), 301k, 100k; 3.32k (R0, the pad's leg) and 1.00k (R0s, the share stage's leg), both 0.1 % 0805 as the ladders; OPA2134 x 4 halves (drive, share stage, makeup, follower); 1.00k (Rg, the drive's leg) and 10.0k (Rd, the divider's leg), both 0.1 % 0805 as the ladders; 1.00k (makeup's leg), 1.21k (makeup); red LED x 11, Vishay TLHR5400 (red GaAsP on GaP; modeled from its data-sheet I-V curve) (feedback strings 1 + 1, first ceiling 2 + 2, second ceiling 2 + 3), 1N4148 x 6 (feedback strings 2, first ceiling 1 + 1, second ceiling 2); 1.00k (the first ceiling, 0.1 % 0805 as the ladders), 1k (the second); Clip: 12-position 6-deck rotary switch, one pole per deck, **make before break**: Grayhill 71B30-06-1-12S-F (71 series, 30 degrees, 1/4 inch shaft, solder lugs; the S is the shorting contact, an N in its place would drop out or burst between two positions; the F is the stop after the last position, and a C in its place would let the knob turn on from 11 to 0; it reaches about 54 mm behind the panel); a small board at the switch for the ladders; 44 resistors, all 0.1 %, 25 ppm/C, 0805 thin film (Yageo RT0805BRD07...L or Vishay TNPW0805 e3; never 1 %, see Clip above), each deck's ladder from its common end, in series, with the position each joint feeds in brackets (position 0 is the common end): deck A 73.2 (1), 26.1 (2), 200 (3), 1.02k (4), 1.72k (5), 2.34k (6), 2.46k (7), 4.12k (8), 5.62k (9), 7.68k (10), 10.5k (11); deck B 21.5 (1), 8.45 (2), 59 (3), 309 (4), 517 (5), 706 (6), 741 (7), 1.24k (8), 1.69k (9), 2.32k (10), 3.16k (11); deck C (the drive's feedback) 232 (11), 88.7 (10), 6.81 (1), 130 (9), 205 (8), 127 (2), 169 (7), 284 (6), 140 (3), 45.3 (5), 60.4 (4); deck D (the divider's top) 3.40k (11), 210 (1), 750 (10), 1.50k (9), 2.26k (8), 549 (2), 2.74k (7), 3.12k (6), 796 (3), 1.09k (5), 459 (4); DC blocking: 22 uF / 35 V bipolar electrolytic x 2 (UES1V220MPM; the drive and share stages' ground legs, under Rg and R0s), 100 uF / 50 V low-leakage electrolytic x 2 (Nichicon UKL1H101MPD, in series with their minus leads joined, under deck A's R0), 2.2 uF / 63 V polyester film (under deck D's 10.0k); on the main board at the op-amps, all C0G: 47p across the share stage's feedback; 470p from the drive stage's output pin to its - input, 47 Ohm from that pin to the switch; 220 Ohm and 3.3 nF (KEMET C0805C332J5GACTU, 5 %) in series between the share stage's inputs |
| Shade | OPA2134 x 2 (band-pass, summer); 22 pF C0G x 3 (across the summer's, the first rectifier's and the offset stage's feedback resistors, at the op-amps); 10 nF C0G x 2, 4.99k x 2, 10.0k; 1 uF / 63 V polyester film ahead of the pot; Shade 2k linear (Alpha RV16AF-41-17K-B2K, 20 %) with 1.5k from wiper to top; 9.53k, 576 Ohm, 680 Ohm; J201 (VCR); 1M x 2; 22k x 2; side chain: 10 nF, 10.7k, OPA2134 x 2 (precision rectifier), BAV199 (the rectifier's pair, low leakage), 1N4148 x 2, red LED (TLHR5400), 10k x 3, 20k, 340k, 2.2k, 1 uF film, 30.1k, OPA2134 x 2 (buffer, offset stage), 10k, 5.11k, trimmer 2k (Shade's rest), 499 Ohm, 5.62k, 4.7k, 1N4148 (clamp) |
| Reverb | Accutronics Type 9 tank 9EB3C1B (three coupled spring pairs, 16.75 in; input E, output B, long decay); 13.7k / 7.5k, OPA2134 half (driver: 10 nF x 2, 68.1k, 158k; 3.32k, 1.0k, 100 nF film) + 47 Ohm; OPA1655 (recovery: 110 Ohm, 8.45k, 2.7 nF, 35.7k, 12 nF; 332k load); 4.7 uF; 499 Ohm; Reverb dual 10k linear (Alpha RV16 dual B10K); 1 Meg wiper to ground |
| Mix, Master | OPA2134 half; 10k, 5.76k x 2; 22 pF C0G x 2 (across the mixer's and the makeup's feedback resistors); 4.7 uF / 63 V polyester film x 2 (in series with the mixer's two inputs); 220 uF / 25 V bipolar electrolytic (UES1E221MHM) ahead of the cascade; Master dual 10k linear (Alpha RV16 dual B10K) as a cascade, 511 Ohm above each gang (on the board, ahead of the lead to the pot's top lug), 1.8k and 120k wiper loads; between its gangs OPA1655, 909 Ohm, 1.24k and another 220 uF / 25 V bipolar (UES1E221MHM) |
| Power driver | J201 x 2 (alike, by your readings: Vp within 30 mV, beta within 6 %), 10 nF film, 680k, 10k, 36.8k, 562 Ohm, 100 uF / 25 V (UKL1E101MPD), 6.8k x 2 (its output cap and 22k load are in the infrasonic stage) |
| Sag | OPA4140 (rectifier, fixed time, the knob's amplifier; the fourth is Q2's bias follower); BAV199 x 2 (rectifier; clamp from ground to Sag's last node, one half used); 9.76k x 3, 4.87k; 100 pF C0G x 2; 120k, 330 nF / 63 V polyester film x 2 in parallel; 3.48k; Sag 10k linear (Alpha RV16 B10K), 100k from its wiper to its start, 47.5k from its wiper to its end; 18.7k |
| Infrasonic stage | OPA2140 (one half; the other follows Gain's section 2); 330 nF polypropylene (CO4), 820 nF polypropylene (CPH2), 3.09k (RPH1), 22.1k (RIN4), 22 pF C0G (CPHF, across the feedback resistor); 20k (RPAI) with 68 pF C0G (CPAI) into the LM3886; the coil's correction: 604 Ohm (RPHF), 51.1k 1 % (RPHG) + 1.2 nF C0G (CPHG) |
| Power amp | LM3886T (the bare-tab part, TI NDJ0011B), with a two-mil mica washer, thermal compound on both its faces and an insulating bush for the screw; 20k, 1k, 100 uF / 50 V low-leakage electrolytic x 2 (Nichicon UKL1H101MPD, in series with their minus leads joined); offset trimmer 100k multi-turn (e.g. Bourns 3296W-1-104) with 10M 1 %; 0.22 Ohm 10 W 1 % non-inductive (sense; Vishay Dale NS010R2200F); Zobel 10 Ohm 3 W + 470 nF (at the chip's pin); output network: Jantzen 000-0060 air-core coil, 0.030 mH, 0.040 Ohm, 14 AWG (Jantzen's list +-1 %, distributor listings +-3 %, sized on +-3 %; substitute any air-core coil of 29-33 uH, 0.035-0.050 Ohm, wire 1.4 mm (15 AWG) or heavier), 10 Ohm 5 W across it; chip-to-jack wiring 18 AWG (1 mm^2) or heavier; speaker jack rated 7 A or more; heatsink |
| Mute hold | 1N4007 x 2, 1N4148, 4.7 uF / 63 V polyester film (as the mixer's), 10k (negative mute supply off the secondary); 1M, 10 uF / 100 V (UKL2A100MPD, delay); BC856B; 10k to pin 8; by rail level: LM4050AIM3-2.5/NOPB (SOT-23, the A grade: 0.1 %; 4.7k feed), LM393B; 54.9k, 10.0k x 3, 215k, 67.3k, 287k, all 0.1 %, 25 ppm/C, 0805 (Vishay TNPW080554K9BEEA, 10K0, 215K, 67K3, 287K in the same code; 67.3k is an E192 value, which that series lists at 0.1 %): fixed, nothing to set; 22k, 4.7k, 10k, 220 Ohm, BC856B, 1 nF x 3 |
| Speaker protection | TI CSD19536KCS x 2 (back to back); Vishay VOM1271T; soft gate 30k (RGX) and 0.47 uF / 63 V film (CGX); 47k LED shunt (RLDK); Vishay SMCJ33CA-M3/52; 1.5k 1 W (Yageo FMP100, LED feed); 22k, 47 uF / 50 V bipolar electrolytic (UES1H470MPM); BC846B x 4 (two detectors, Darlington pair), 1N4148 (positive detector's emitter); turn-on delay 243k (RPDL) and 3.9 uF / 63 V film (CPDL), 221k (RPDB), 100k (bleed on the Darlington's output device); power-on hold: BC846B (QHD), 0.47 uF / 63 V film (CHD), 1M (RHD), 270k (RHDE), 1N4148 (DHD); mains-loss sense: 1N4007 x 2 (DAC1, DAC2), 4.7 uF / 63 V film (CAC), 10k (RAC), 562k (RQB1), 56.2k (RQB2), 470k (RQA), BC846B x 2 (QACB, QACA); short detector: OPA2134; BC846B x 6; 1N4148 x 3; 10k x 2, 30k, 40.2k (1 %), 47k x 2, 18k, 8.2k, 220, 392k (RSCB), 280k (RSM), 48.7k (RSHB), 40.2k (RBLD); 47 nF x 2; 10 uF / 100 V (UKL2A100MPD, CSM) |
| Speaker | 12 in, 8 Ohm, e.g. Jensen C12N (open-back 1x12 combo) |
| Mains side (120 V) | IEC C14 inlet with earth; fuses 5 x 20 mm, 250 V, slow-blow, in insulated holders: T6.3A (F1, Littelfuse 021806.3MXP) and T4A x 2 (F2, F3, Littelfuse 0218004.MXP); thermal cutoff SEFUSE SF90R0 (one-time, holds 79 C, open by 94 C; leads crimped, not soldered); double-pole mains switch, 4 A or more with a rating for capacitive inrush |
| Supply | 2 x 20 VAC toroid, 200 VA (e.g. Antek AS-2220); 4 A bridge (e.g. GBU4D); 10 mF / 50 V per rail (e.g. LLS1H103MELB); 4.7 mF / 50 V per rail at the LM3886 (e.g. LLS1H472MELA); +22 V JFET rail: a charge-pump doubler tap on one half of the secondary (47 uF / 100 V, UPW2A470MPD, 1N4007 x 2, 47 Ohm, 220 uF / 100 V, UPW2A221MHD) into an LT3014B low-dropout regulator (2.2 uF / 100 V X7R on OUT, TDK C3225X7R2A225K230AB, and 1 uF / 100 V X7R on IN, e.g. TDK C3216X7R2A105K160AA, at its pins: it needs at least 0.47 uF with ESR of 3 Ohm or less right at OUT. TDK's own curves for that part give 1.82 uF at 22 V DC, about 1.4 uF after tolerance and temperature, and ESR under 1 Ohm from 1 kHz up, 10 mOhm at 100 kHz), then 100 Ohm / 1000 uF / 35 V (UPW1V102MHD) (the reservoir's own sag at full load and -10 % mains leaves no headroom for any regulator there); LM317 / LM337 (+-15 V, small heatsinks: 1.1-1.5 W each; 240 Ohm and 2.61k set each voltage) |

Supply capacitors, which the netlist does not hold (2026-12-24): 100 nF / 50 V X7R from each supply pin to ground, within 5 mm of the pin, at every small package: 5 x OPA1655, 8 x OPA2134, 1 x OPA2140, 1 x OPA4140, 1 x LM393B, so
31 in all; at the LM3886's two supply pins 100 nF / 100 V X7R each, beside the 4.7 mF; at the LM317 and the LM337 100 nF / 100 V X7R from input to ground and 10 uF / 100 V electrolytic (UKL2A100MPD) from output to ground, which the LM337 needs to be stable.

DC-blocking caps (2026-12-14; DESIGN.md "DC on the controls"): ten caps keep the op-amps' offsets off every pot and switch deck. The bipolar electrolytics (Nichicon UES, 25 to 50 V, +-20 %, -40 to +85 C) see only millivolts of bias: each sits where the DC is an op-amp's offset (OPA2134: 3.5 mV maximum) times at most unity, so the 25 V rating is pure margin and the polarity never matters. The films are polyester (PET), 63 V, +-10 %. In band they cost 0.033 dB at most from 41 Hz up (0.13 dB at 20 Hz).

## Verification (ngspice-47; scripts in verify/)

**Which circuit a figure is from.** The circuit changed on 2026-12-23 and 24 (the pairs' split tails, Q2's bias, the protection's resistors, the input's guard). Only rows dated 2026-12-23 or later are
measured on it; the others are from earlier builds and stand here until each check is run again.

- **Operating point** ([`op.py`](verify/op.py)): every J201 well inside the data sheet (VDG 40 V, VGS -40 V, PD 350 mW for SOT-23):
  Q1 0.170 mA / Vds 8.0 V, Q2 0.131 mA / 11.0 V, the Clip pair 0.136 mA each / 15.3 V, the power-driver pair 0.203 mA each /
  20.4 V (the highest VDG, 20.6 V; on the regulated rails since 2026-12-09), the Shade VCR at rest Vgs -1.62 V (Vto -0.60 V: off). Dissipation 1.4-4.2 mW.
- **Every element has a part** ([`parts_check.py`](verify/parts_check.py), 2026-12-24): each element of the signal deck, the transformer deck, the power events' decks and
  Clip 0 to 11 is a part in [`parts.csv`](parts.csv) at the netlist's value, or has a declared reason not to be one (the guitar, the speaker, a current probe): PASS, 447 elements in 16 forms. Its
  self-test plants five faults and misses none.
- **Power loop** ([`loop.py`](verify/loop.py)): LM3886 with voltage + current feedback into the speaker model and Zobel, loop gain
  crossing 344 kHz, phase margin 70 deg (Gain 5 / Master 6, Master 10, Sag 10). The macro's second pole (1 MHz) is an assumption: TI publishes
  only "stable at a closed-loop gain of 10 or greater". With it at 0.5 or 2 MHz the margin is 57 or 79 deg.
- **Noise** ([`noise.py`](verify/noise.py)), at the speaker terminals with the guitar plugged in and silent: at the defaults
  (Gain 8 / Master 5, Sag 0, 2026-12-25) -56.3 dBV(A), -56.2 with Shade 0, -56.4 with Shade 10, -55.6 with Reverb 10. (2026-12-24) -61.0 dBV(A) at
  Gain 5 / Master 6, -58.6 at Gain 5 / Master 6 / Reverb 10, -43.9 at Gain 10, -79.0 at Master 0, -24.4 with Gain, Master, Treble and Bass all at 10 (small-signal: the real
  amp's stages compress their own hiss there); with the humbucker and 470 pF of cable -61.4 and, at Gain 10, -44.9.
- **Regulators** ([`regulators.py`](verify/regulators.py)): at Sag, Master, Gain, Treble and Bass 10 on two hard DIs (+6 dB), each
  regulator's input at its lowest instant (the ripple trough) against its output + dropout + 1 V. The +22 V JFET rail: its doubler
  tap's trough is 49.8 V at nominal mains and 44.6 V at -10 % (needs 23.7); on the + reservoir it would be 24.9 V and 22.3 V, which
  no regulator can work from at -10 % (the dip is the winding's own sag under the power amp's load, so a plain peak tap on the
  same winding fails too). The doubler starts cold and is still charging at the measured troughs (it levels off in ~1.5 s), so these
  are low. The +-15 V LM317 / LM337: 9.9 V of headroom at nominal mains, 7.2 V at -10 % (need 4). Their least load (10 mA at most on
  either sheet) needs no bleeder: the circuit draws 97 mA from each, and the program dividers alone 5 mA. High mains, +10 %, idle: the
  doubler levels off at 59.3 V against the LT3014B's 80 V maximum (20.7 V of margin), the reservoirs at 30.0 V. That figure treats
  the transformer's 20 VAC as its open-circuit voltage; Antek does not publish the AS-2220's regulation, and a toroid of this size
  typically rises a few percent unloaded (+6 % puts the doubler near 63 V, still under 80). Measure the unloaded secondary at your
  highest mains before first power-up: above about 29 VAC per half the doubler would pass 80 V.
- **Responses** ([`corners.py`](verify/corners.py), [`knob_quarters.py`](verify/knob_quarters.py)): Treble moves 12.3 dB over its
  travel (quarters 6.9 / 2.8 / 1.6 / 1.2 dB); Shade's depth (gate held on) 11.9 dB (2.6 / 4.6 / 1.8 / 2.9); Bass 11.2 dB in
  100 Hz - 5 kHz (2.4 / 1.8 / 5.1 / 1.9; at the taper band's and resistance tolerance's corners the smallest quarter is 1.19 dB). With the catalogue tapers (2026-12-09; Bass has a taper of its own since 12-27, below); the other figures below predate them and are being re-run.
- **Power cycle** ([`power_cycle.py`](verify/power_cycle.py)): the real supply from cold (transformer, bridge, reservoirs, Sag,
  doubler and LT3014B, LM317 / LM337), with the LM3886's under-voltage behavior from its data sheet (biasing off while
  |V+| + |V-| <= 12 V, muted below 0.5 mA out of pin 8): power-on, a 3-cycle and a 300 ms mains dropout, a 2 s dropout, power-off.
  Without the mute hold the speaker jumped to 16.8 V at power-on (11.0 V still there 100 ms later: the driver's drain step reaches
  the LM3886 through its input capacitor while it un-mutes at ~40 ms), 4.1 V after the 2 s dropout. With it every event stays at or
  under 2 mV at the speaker, at Gain 5 / Master 6 and at Gain / Master / Treble / Bass / Sag 10 with the mute hold's transistor (a 2N3906 then) at a beta of 100 and 300; it
  un-mutes at 3.12-3.18 s. (With 4.7 uF in the delay the hot case un-muted at 1.5 s and showed 0.34 V: hence 10 uF.) Rerun
  2026-12-10 with the final driver caps and corrected smooth-limit helpers (ngspice clamps exp() near exp(228), so the old
  softplus form pinned the regulators; earlier figures from this harness are void).
- **Speaker protection** ([`dc_protect.py`](verify/dc_protect.py), [`dc_detect.py`](verify/dc_detect.py)): the whole amp from cold
  with the speaker switch (the family's block, its models unchanged). It closes 0.16-0.24 s after power-on (+-10 % mains, the
  Darlington's beta typical and 80) (**old MOSFET, void**, with every time, energy and voltage below that belongs to the switch); the mute hold keeps the power-on quiet until ~3.1 s. An output device shorted to a rail at
  Sag 10 opens it in 98.6 ms (+) and 53.9 ms (-), at Sag 0 (the stiffest rail) in 45.1 ms (+) and 27.1 ms (-); the speaker is
  under 0.17 V 100 ms after the trip. The break, read on the solver's actual time points: 3.64 A at Sag 0, 43.7 V peak across the
  switch (the SMBJ33CA clamping; the IRLB4030s' VDSS is 100 V, no avalanche), the TVS's worst window 6.3 % of its rating derated to
  70 C (DESIGN.md). Detector alone: it trips on +1.06..+1.08 V and -1.07..-1.20 V of steady DC; in 0.36-0.68 s at +-2 V, 3.3-4.2 s at
  +1 V, not at +-0.5 V. No chatter: 40 Hz at full power, and low E and E chord renders at Gain / Master / Treble / Bass / Sag 10 and
  at Gain 10 + Bass 10, move the detector at most +0.11 / -0.08 V against its trip points, and VGS never falls below 8.29 V. The switch
  stays closed through power-off (VGS 6.98 V 5 s after); the mute hold covers power-off.
- **Solver options:** every transient runs gear (maxord 2), reltol 5e-4, abstol 1e-9, vntol 2e-6, with full-precision times.
  abstol 1e-9 (from 1e-10) clears stalls at the hottest settings; against 1e-10 it moves Gain 5 / Master 6 by -0.0006 dB (residual
  -65.0 dB; the solver's own floor, from a 2 % reltol nudge, is -66.6 dB) and the hot corner by -0.0001 dB (-62.9 dB, against a
  reltol-nudged 1e-10 run, because 1e-10 itself stalls there).
  Whole-amp transients with the speaker switch (dc_protect.py, power_cycle.py --switch) run gear with reltol 1e-3, abstol 1e-9,
  vntol 1e-5, chgtol 1e-13, gmin 1e-10, rshunt 1e12 and a 2 us step cap: the only set found that steps through the switch's
  abrupt VOM1271 card at full length. The results do not depend on it (DESIGN.md: a smooth switch model on two other gear sets
  agrees within 0.02 ms, 0.1 mV and 0.2 V).
- **Headroom** ([`headroom.py`](verify/headroom.py), the puzzle DI +6 dB): at Gain / Treble / Bass / Master 10 the tightest audio op-amp
  is the Clip input buffer (3.0 V of margin); with Reverb 10 and the recordings 12 dB up the recovery keeps 1.3 V and the
  mixer 1.2 V (DESIGN.md, "Reverb: how loud"); the side chain's rectifier and offset amp
  saturate on the hardest picks, by design (they only drive the gate clamp). The LM3886 clips at its rails there, as it should.
  The tank's input coil: at most 6.2 mA RMS, 6.8 ampere-turns (a held 175 Hz, Gain 10 and Clip 11; the maker's 3.1 mA is a nominal drive, not a rating).
- **Sag** ([`sagfast.py`](verify/sagfast.py), a bench from the mixer to the speaker; it agrees with the whole amp within 0.05 dB): at Gain 8 / Master 10, Sag 5 / 10 squash a held chord's sustain by 1.6 / 3.3 dB
  against its attack and make it 1.7 / 3.5 dB quieter; at Gain 5 / Master 8, 1.4 / 2.9 dB and 1.4 / 3.0 dB (the whole amp, 2026-12-25). No held note swells back. No op-amp of the circuit comes nearer than 8.4 V to its limit
  (`hand`), also with a 4 ohm speaker connected by mistake. The whole amp over Gain and Master: [`sagmap.py`](verify/sagmap.py).
- **Wide edge** (single held note, C#3 at 77.46 s of the puzzle DI, Gain 7.5, Clip 0): pdl -16.2 / -15.8 / -13.3 / -7.9 / -2.4 dB at
  pick level -18 / -12 / -6 / 0 / +6 dB, never more than 5.4 dB per 6 dB step. At Clip 11 (the LED knee): -16.4 / -14.6 / -8.2 / -4.4 / -1.5 dB, narrower in the middle
  (6.4 dB per 6 dB step), as an LED knee is.
