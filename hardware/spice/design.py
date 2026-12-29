"""Rickhouse: every part value and every knob law, in one place (SPDX-License-Identifier: AGPL-3.0-or-later).

netlist.py builds the ngspice netlist from these values; the plug-in will be generated from the same file later.
Values are E96/E12 (resistors) and E6/E12 (capacitors) unless noted. Pots: the knob reads 0..10; every pot is linear but
Treble and Bass, whose tapers are made to order (TONE_TAPER).
"""
import math

# ------------------------------------------------------------------ the guitar (a Telecaster bridge pickup) and its cable
# Fender's vintage-style Tele bridge pickups: 3.6-4.1 H, 6.6-7.75 k (Pure Vintage '52 3.8 H / 6.6k; '51 3.9 H / 7.15k;
# Vintera '50s 4.09 H / 7.75k). Winding capacitance: Lemme, Tele bridge 160 pF. Eddy-current loss: a parallel resistance chosen
# so the unloaded resonance Q matches Lemme's measured Q of 3.7 with 470 pF (derivation in hardware/README.md).
PICKUP = dict(L=3.9, Rdc=7.0e3, Cp=160e-12, Reddy=400e3)
# The owner's Nashville Tele (Player Plus pull-knob behavior, so likely Player Plus Noiseless pickups: not confirmed). Fender publishes no
# Player Plus Noiseless figures; its other Noiseless Tele bridges span 3.1-4.9 H and 9.9-13 k (Vintage Noiseless 4.9 H / 13.0k;
# Gen 4 3.6-4.0 H / 10.6k; Ultra Noiseless Vintage 3.1-3.5 H / 9.9-10.5k). Stand-in: Gen 4's 3.8 H / 10.6k, winding C as above.
# Selected with RH_PICKUP=noiseless (used for the DI inversion and the SPICE pickup alike, so the amp sees the same pickup).
import os as _os
if _os.environ.get("RH_PICKUP") == "noiseless":
    PICKUP = dict(L=3.8, Rdc=10.6e3, Cp=160e-12, Reddy=400e3)
GUITAR = dict(vol=250e3, tone=250e3, tone_c=50e-9)      # Fender wiring: 250k volume and tone, .05 uF (both on 10)
CABLE_C = 300e-12                                        # 3 m at 100 pF/m (KLOTZ: 65-115 pF/m)
# The recording interface's Hi-Z input (Apollo Twin X): 1 M (UA's hardware manual). Its capacitance is not published: assumed.
# (2026-12-24, verify/infault.py) a stop on the guard, a 10 V zener (BZX84C10) and a 1N4148 from the guard to ground. Without it the follower could latch: past its input range (2.25 V
# under the rail) the output stands at the rail, the guard follows, and the BAV199 feeds the input node from the guard, which held it at 14 V for as long as a source stepping 12 V or
# more stayed plugged in. The stop must hold the guard under that range at the LM317's lowest +15 V: an 11 V part at the top of its range does not. RH_GUARDZ=off = without.
IN_GUARDZ = _os.environ.get("RH_GUARDZ") != "off"
# (2026-12-24, verify/infault.py corners) 100 ohm between the jack and the input capacitor. Without it a live 18 V cable plugged in while the rails are down put 17.7 mA into the input
# op-amp's pin (its sheet allows 10): the clamp diodes took amperes and dropped volts. With it they take at most 0.17 A, and the pin 4.5 mA.
IN_RSER = float(_os.environ.get("RH_RSER", 100))
APOLLO = dict(R=1.0e6, C=100e-12)   # C: ASSUMED (UA publishes none); to be replaced by a measurement, with IN['Cin'] below

# ------------------------------------------------------------------ supplies
VJ = 22.0          # JFET rail (modeled ideal: regulated): an LT3014B low-dropout regulator (80 V in, 20 mA, 0.35 V dropout) on its own
                   # charge-pump tap (JTAP below), then 100 ohm / 1000 uF to the JFET loads (the LT3014B's 150 uV noise: the JFET drains
                   # have no supply rejection). History (2026-12-09, verify/regulators.py): on C_RES+ an LM317 lacked its 3 V at Sag 10 /
                   # Master 10 (trough 24.86 V); a TPS7A4901 there failed at -10 % mains (trough 22.25 V); a plain diode-capacitor tap on
                   # the same winding failed too (22.30 V): the dip is the winding's own sag under the power amp's load, not ripple
VOP = 15.0         # op-amp rails, LM317 / LM337 (+-15 V, modeled ideal; 7.2 V over their output at the worst dip at -10 % mains; 1-1.4 W each: small heatsinks)
VREF_DIV = (200e3, 22e3)   # Q1's gate reference from VJ: 22 * 22k / 222k = 2.18 V, 10 uF to ground
XFMR = dict(vac=20.0, rw=0.25, f=60.0)  # 2 x 20 VAC toroid (e.g. Antek AS-2220, 200 VA); winding resistance per half (assumed)
C_RES = 10e-3      # reservoir per rail (2 x 4700 uF + ... : 10 mF)
C_LOC = 4.7e-3     # at the LM3886, wired to the reservoir (until 2026-12-24 Sag's rheostat, 0-10 ohm per rail, sat between them)
# Sag (2026-12-24, updated 2026-12-29, DESIGN.md "Sag"): the speaker's voltage (po), rectified (Rs, Rr, Rr2, two BAV199 halves), smoothed in a fixed time (Rf x two Cf, 79 ms; two, so that one that opens only halves it) and scaled by the knob, goes through
# Rk into the driver pair's sources: it takes tail current away, so the pair's ceiling falls as a tired supply's would. Sensing voltage instead of current keeps sag decaying with a held chord's envelope rather than rising as speaker impedance drops at low frequencies. The knob is one linear pot, from its start to the wiper the last
# amplifier's feedback, from the wiper to its end, with RL across, in series with Rk: the droop goes as x / (Rk + (1 - x) Pot || RL). At 0 the last amplifier stands at 0 V. Rpar: the pot's track open.
SAG = dict(Rs=499e3, Rr=49.9e3, Rr2=24.9e3, Cr=100e-12, Rf=120e3, Cf=0.33e-6, Rin=10.5e3, Pot=10e3, Rpar=100e3, RL=47.5e3, Rk=18.7e3)

# ------------------------------------------------------------------ input
# (2026-12-14, the input follower: UH-20's input block, DESIGN.md "Input") the jack's 1.5M and the C0G (Cin; sized so a pickup's
# resonance stays where the 10k stopper and Q1's gate capacitance put it), the 100 nF film into the follower's 2.2M to the gate
# reference (Q1's bias and the pickup's resistive load as before), RPI from the clamp node to the OPA1655's + input, the guarded clamp
# (BAV199 antiparallel to a guard node fed from the follower's output through Rgd, BAV99 from the guard to +-15 V), and the follower
# driving Q1's gate DC-coupled through Rgate: a hot pick's gate current comes from the op-amp and charges no capacitor.
# Cin 110 pF C0G (E24): the resonance at 2437 Hz (Tele bridge) and 2465 Hz (humbucker) exactly as before, speaker -0.02..+0.06 dB
# 41 Hz-20 kHz (work/inblock/inresp.py). Rpi 390R by UH-20's rule (the smallest standard value that keeps the op-amp's input at or
# under half its 10 mA absolute maximum in every steady fault: 4.68 mA at 18 V; 360R gives 5.06, 330R 5.50: work/inblock/infault.py).
# RH_INPUT=old builds the circuit before it (Rstop 10k, the 100 nF at the gate), for comparisons.
IN = dict(Rjack=1.5e6, Cin=110e-12, Cc=100e-9, Rbias=2.2e6, Rpi=390.0, Rgd=1e3, Rgate=100.0)
# (2026-12-15, ruled) the jack presents the interface's load, the sound having been chosen through it (APOLLO above), not a valve
# input's: Rjack 1.82M, so 1.82M || RB1 2.2M = 996k; the C0G PROVISIONAL at 47 pF, the minimax over the interface's unpublished
# 0-100 pF (worst Tele 0.23 dB, humbucker 3.0 %; work/inblock/jackload2.py). When the interface's capacitance is measured (the owner's
# task: cable alone, then in the Hi-Z jack, tip to sleeve), Cin = that figure less the layout's 5 pF, and APOLLO['C'] is the same
# measured figure (re-check the DI inversion if it is far from 100 pF).
IN = dict(IN, Rjack=1.82e6, Cin=33e-12, Cpi=15e-12)   # (2026-12-25) the jack's 47 pF in two: 15 pF of it behind the 390 ohm, at the follower's + input, for its loop and against radio
# (2026-12-25) every op-amp stage 45 degrees of phase margin or more with a board's strays (verify/stageloop.py): Cfb across the feedback resistors of B3, VC, SH, MX, MK, PH and Shade's first rectifier; Cg2f from Q2's gate follower's + input to ground
LOOP = dict(Cfb=22e-12, Cg2f=10e-12)
IN_OLD = dict(Rjack=1.5e6, Cin=100e-12, Rstop=10e3, Cc=100e-9, Rbias=2.2e6)
FOLLOWER = _os.environ.get("RH_INPUT", "follower") != "old"

# ------------------------------------------------------------------ Q1: J201, gate at the 2.2 V reference, degenerated for headroom
Q1 = dict(Rd=68e3, Rs_a=12e3, Rs_b=2.2e3, Cs_b=47e-6)

# ------------------------------------------------------------------ tone stack (driven by a follower through Rsrc)
# (2026-12-09) Bass on a stocked Alpha A50K (was a 100k 7.5 % law no catalogue offers), the stack re-centered on it: Cb 220 -> 150 nF,
# Cm 120 -> 100 nF. Against the old law: largest third-octave difference 2.16 dB over Bass 0-10 (Treble 6), quarters 2.7 / 2.0 / 4.4 /
# 1.0 dB (was 1.4 / 3.6 / 3.8 / 1.0); defaults move -0.10..+0.99 dB; Treble's quarters unchanged (6.2 / 2.7 / 1.6 / 1.1). A taper
# resistor cannot steepen a rheostat (across it, it only flattens the law): best such build 2.97 dB, last quarter 0.4 dB (work/tapers).
# (2026-12-09, second pass: the rule must hold across the part's whole tolerance band) Bass on an Alpha A25K rheostat, the stack
# re-centered on it: Rmid 2.7k, Cb 680 nF, Cm 68 nF. Every Bass quarter >= 1 dB and none > 60 % at every corner of the taper band
# (10-25 % at mid) x total resistance +-20 % (worst 1.19 dB / 54 %); nominal 2.4 / 1.8 / 5.1 / 1.9 dB; largest third-octave
# difference vs the old law (100k 7.5 %, Cb 220 nF, Cm 120 nF, Rmid 3.3k) 3.85 dB; Treble 6.9 / 2.8 / 1.6 / 1.2; defaults
# -0.95..+0.18 dB. The first pass (A50K, Cb 150 nF, Cm 100 nF) failed at the band's 25 % end (last quarter 0.8 dB). No B-taper
# build passes at every corner (work/tapers/bass_tol2.py).
STACK = dict(Rsrc=15e3, Ct=330e-12, Rslope=39e3, Cb=680e-9, Cm=68e-9, Rmid=2.7e3, Pt=100e3, Pb=25e3)
# (2026-12-09, second pass: the old law's depth) The level knobs are dual-gang linear pots (Alpha RV16 dual B10K) wired as a passive
# cascade (gang 2's top on gang 1's wiper), each gang's wiper loaded by a resistor to ground: Gain and Master 2.2k / 120k (their next
# stages are 1M gates), Reverb 3.9k / 100k (into the mixer's 10k). Nominal level at 10 / 25 / 50 / 75 / 90 %: -43.6 / -30.4 / -19.8 /
# -11.4 / -5.5 dB, within 1.6 dB of the old (81^x - 1) / 80 law at 25-90 %; quarters 10.6 / 8.4 / 11.4 dB. Spread over the track's
# band (40-60 % at mid, gangs within Alpha's 2 dB tracking) x +-20 %: 7.3 / 8.7 / 5.0 dB at 25 / 50 / 75 %, about the single A pot's
# (8 dB at noon); the spread is set by Alpha's linearity band, not the build (work/tapers/level_cascade.py). Superseded: B100K + 56k
# (even but shallow: 25 % at -15 dB, noon 10 dB hot).
GAIN_LF = (2.2e3, 120e3)
GAIN_CIN = 220e-6                                    # (2026-12-14) bipolar electrolytic, 25 V, ahead of the Gain cascade (B2's offset off the pot)
GAIN_POT = 10e3                                      # the Gain knob (the preamp's drive into Q2)
# (2026-12-23) The Gain knob's second section sits after Q2, not ahead of it: both ahead put 34 dB of cut before Q2 at Gain 2, so a quiet clean note sat close
# to Q2's own noise (7.6 dB noisier than the family's Hanwell at the same loudness; DESIGN.md, "The Gain knob's second section follows Q2"). Section 1: the wiper
# loaded with Rl1, into Q2's gate follower. Section 2: from the share amplifier (XB3) through Cc into the pot, its wiper into the spare half of the infrasonic
# stage's OPA2140, which drives the Clip pad (whose resistance changes with Clip). Rl1 gives the knob the law it had, within 0.05 dB from 1 to 10.
# RH_GAIN=old: both sections ahead of Q2 (GAIN_LF).
GAIN_AFTER = None if __import__("os").environ.get("RH_GAIN") == "old" else dict(Rl1=1.74e3, Cc=22e-6, part="OPA2140", Rout=100.0, Rfb=1e3, Cfb=220e-12)   # (2026-12-25) Rout, Rfb, Cfb: the follower kept stable into its lead to the Clip switch, Rout inside the loop

# ------------------------------------------------------------------ Q2: J201 common source
Q2 = dict(Rleak=180e3, Rd=82e3, Rs_a=590.0, Cc=47e-9)   # (2026-12-27) with the stiff bias below; Rleak 180k with 47 nF is a 19 Hz corner, in place of the one the old source leg made
Q2_OLD = dict(Rleak=1e6, Rd=68e3, Rs_a=680.0, Rs_b=1.5e3, Cs_b=22e-6, Cc=47e-9)
# (2026-12-15; F chosen 2026-12-15, the default since staging 2026-12-16) Q2's gate drive. At the hot corner +12 dB over natural, Q2's gate conducts up to 1.2 mA
# (190-400 nC a hard pick) into the 47 nF: the gate shifts -1.1..-1.5 V, Q2 goes to cutoff, the Clip stage's duty moves 0.57 -> 0.85
# and the power stage clips on one rail for ~0.25 s (the 47 ms of 47 nF / 1M) - the ladder's hot-corner loss (work/inblock: inject.py,
# q2an.py, cand.py). RH_Q2: "old" (before), "follower" (the design) (the 47 nF / 1M into an OPA1655 half that drives the gate DC-coupled through
# Rg: the conduction memoryless, Q2's bias and clip untouched), "a1f" (the follower plus the gate at vref and a degenerated source),
# "a2f" (the follower, the gate at vref, today's operating point)
Q2_DRIVE = _os.environ.get("RH_Q2", "follower")   # (2026-12-16, staged: F is the design, DESIGN "Q2's gate: a follower")
Q2_F = dict(Rg=100.0, part="OPA1655")   # (2026-12-15, final: OPA1655 at 100R, hiss +0.14 to +0.17 dB(A) at low gain, floor = the
                                          # follower's own voltage noise, work/inblock/q2_noise2.log; OPA1642 at 1k was +0.54 to +0.63)
Q2_A1F = dict(Rs_a=1.0e3, Rs_b=11e3)
# "a2f": the follower with the gate at vref and today's operating point kept (0.131 mA, drain 13.1 V on the card: RS2B 18.2k, 680R
# unbypassed as today, CS2B 10 uF for today's 8.6 Hz bypass corner): today's voice, the spread of a degenerated stage
Q2_A2F = dict(Rs_a=680.0, Rs_b=18.2e3, Cs_b=10e-6)
# Q2's bias (2026-12-27; ruled): a stiff one, set by a trimmer. TQ2, a 10k 25-turn cermet from a 10 V shunt reference (LM4040, fed 2.49k from +15 V) to ground, and a fixed 54.9k from the same
# reference meet at wtm (1 uF film to ground); 20k on to the input of a follower (a quarter of Sag's OPA4140; 1 uF film there), whose output holds the source node s2b through 150 ohm, with
# CS2B 3.9 uF on s2b. Set once per amp for 11.3 V at Q2's drain. Before, s2b hung on 6.04k and charged with every hard pick, so a held chord lost level for tenths of a second. Being stiff, the bias no
# longer adjusts itself to the part: a J201 whose trimmer isn't set can rest cut off or in triode (.5 to 21 V over the accept window), so setting it is compulsory (DESIGN.md, "J201 parts and Q2's bias").
# The base current returns through 6.04k to q2k, one 1N4148 drop under ground (15k to -15 V, about 1 mA; 22 uF, + to ground): the drop falls 2 mV/C, which cancels the JFET's threshold drift
# (-2.5 mV/C). pos: the wiper's place from the reference (0) to ground (1). verify/q2rest.py holds all of it.
# RH_Q2TRIM (comparisons): "nodiode", this bias with a fixed 0.62 V in the diode's place; and the stage as it was, on Q2_OLD: "before" (a trimmer between the +-15 V rails straight into s2b, until 2026-12-27), "off" (no trimmer,
# RS2B 1.5k to ground), "plain" (the trimmer alone, 27k), "R,Cs" ("before" with another RS2B and CS2B).
Q2_TRIM = dict(ref=10.0, Rref=2.49e3, pot=10e3, pos=0.7214, vd=11.3, Rfix=54.9e3, Rw=10e3, Rin=20e3, Cm=1e-6, Cin=1e-6, part="OPA4140", Rout=150.0, tc=dict(Rs_b=6.04e3, Cs_b=3.9e-6, Rpull=15e3, D="D1N4148", Cd=22e-6))
_q2t = _os.environ.get("RH_Q2TRIM"); _q2b = dict(pot=10e3, R=82.4e3, Cm=1e-6, pos=0.490, vd=13.11, tc=dict(Q2_TRIM["tc"])); Q2_BEFORE = _q2t not in (None, "", "nodiode")
if _q2t == "nodiode": Q2_TRIM["tc"]["D"] = None
elif Q2_BEFORE:
    Q2 = Q2_OLD
    Q2_TRIM = None if _q2t == "off" else dict(pot=10e3, R=27e3, pos=0.4957, vd=13.11) if _q2t == "plain" else _q2b if _q2t == "before" else dict(_q2b, tc=dict(_q2b["tc"], **dict(zip(("Rs_b", "Cs_b"), map(float, _q2t.split(","))))))
# "dcg": the Gain wiper DC-coupled to Q2's gate through Rg, no follower and no coupling cap (the pot's top is already AC-coupled by
# CGTOP 220 uF; the gate's forward current returns through the pot's legs and CGTOP, a few kilohms instead of the 1M)
Q2_DCG = dict(Rg=100.0)   # (100R: hiss +0.00 to +0.03 dB(A), q2_noise_d.log; 1k was +0.21 to +0.25)
# the stagger attenuator from Q2's drain to the Clip stage's buffer
STAG_OLD = dict(Cc=15e-9, Rt=1e3, Rb=47e3)   # (2026-12-06) 15 nF: a first-order cut near 85 Hz ahead of the Clip stage (tighter low notes)
# (2026-12-15, the op-amp range audit) B3's input followed Q2's drain through CST to -13.9 V at the rated input and -17 V at +24 dB,
# past the OPA2134's guaranteed -12.5 V and past the rail itself (its input diodes would conduct through the 1k and charge CST).
# Now cpi taps the same 48k at k = 29.4 / 48.1 = 0.611 and B3 makes it up (non-inverting, 1 + 6.04k / 10.0k = 1.604): cp / sta is
# 0.9804 against 0.9792 before (+0.011 dB), the corner moves 0.1 %, B3's input peaks at -10.4 V at +24 dB, and its output still
# clips at the rail where the Clip stage was fitted. RH_B3=old: the previous network (before / after comparisons).
STAG = (STAG_OLD if _os.environ.get("RH_B3") == "old" else dict(Cc=15e-9, Rt=18.7e3, Rb=29.4e3, Rf=6.04e3 if Q2_BEFORE else 4.64e3, Rg=10.0e3))   # (2026-12-27) Rf 4.64k: Q2 with 82k and 590 ohm has more gain; this takes it back
# (2026-12-15) B1 (Q1's follower): its input reaches +10.86 V on hard picks, 0.64 V inside the OPA2134's +11.5 V; the OPA1655 takes
# +12.75 V (SBOS901C). RH_B1=OPA2134: the previous part.
B1_PART = _os.environ.get("RH_B1", "OPA1655")

# ------------------------------------------------------------------ Clip (one string set and two ceilings, 2026-12-25)
# The J201 long-tailed pair (the symmetric soft squash) is always in. Clip is a 12-position, 6-deck rotary switch, 0.1 % resistors, its positions fixed resistor values; B and C each run on two decks in parallel (an open contact there would be a jump up):
#   deck A, the pad: a resistor ladder in series into R0 ahead of the pair, R0 / (R0 + a);
#   deck C, the drive: a non-inverting stage's feedback over Rg, 0 to 7.9 dB, so the strings are driven at the level where they clip;
#   deck B, the share stage: a non-inverting stage with b || the LED strings as its feedback, the exact inverse of the pad. At Clip 0 (b = 0) the strings carry nothing;
#   the first ceiling, two red LEDs and a 1N4148 each way behind Rc; it rounds what the strings leave, on both halves;
#   deck D: takes the drive off again (its bottom over a capacitor, so at DC it takes off nothing), and a fixed makeup;
#   the second ceiling: Clip 0's level limit, the strings there were before; then a follower.
# A clean signal sees unity at every position, within 0.9 dB (the trim, which holds loudness).
CLIPJ = dict(Rd=47e3, Rt=56e3, Rgate=100.0, Rdiv_t=301e3, Rdiv_b=100e3)
# CJO, the pair's output capacitor into the 301k / 100k divider: 100 nF polypropylene (2026-12-25; 220 nF into 440k before), corner 4 Hz. At its leakage bound (2.5 GOhm) 6 nA: 0.5 mV on the decks.
CJO_C = float(_os.environ.get("RH_CJO", "1e-7"))
# The feedback strings (2026-12-25): output-positive one red LED and two 1N4148, output-negative one red LED: 1.8 to 1. Both halves are heard.
CLIPL = dict(Rled=47e3, n_dn=0, n_si=0, n_up=0, n_up_si=0, n_cu=1, n_cu_si=2, n_cd=1, n_cd_si=0)
# Clip's fixed parts (2026-12-25; DESIGN.md, "Clip: one string set, two ceilings"). R0 / R0s: the pad's and the share stage's legs. Rg: the drive stage's leg, C_gl its and the share stage's DC block (bipolar, 25 V: unity
# at DC). ceil1: the first ceiling, behind the share stage through Rc; deck D hangs straight on it (its top is counted with Rc's 1k, all at 1.1 times the drive stage's impedances), Rd over Cdv (film) its bottom, Rmf / Rg the
# makeup's 2.21. ceil2: the second ceiling, behind the makeup through Rc2, today's strings; its follower drives the next stage. Cfa: the drive stage's lead capacitor.
CLIPS = dict(R0=3.32e3, R0s=1.0e3, Rg=1e3, Rd=10e3, Rc=1e3, Rc2=1e3, Rmf=1.21e3, Rlag=220, Clag=3.3e-9, Rbo=47, Cgl=22e-6, Cdv=2.2e-6, Cpad=50e-6, Cfa=470e-12,
             # the switch's decks: series resistors between taps, from the deck's common end, each with the position its far end feeds (position 0: the common end itself)
             A=[(73.2, 1), (26.1, 2), (200, 3), (1020, 4), (1720, 5), (2340, 6), (2460, 7), (4120, 8), (5620, 9), (7680, 10), (10500, 11)],
             B=[(21.5, 1), (8.45, 2), (59, 3), (309, 4), (517, 5), (706, 6), (741, 7), (1240, 8), (1690, 9), (2320, 10), (3160, 11)],
             C=[(232, 11), (88.7, 10), (6.81, 1), (130, 9), (205, 8), (127, 2), (169, 7), (284, 6), (140, 3), (45.3, 5), (60.4, 4)],
             D=[(3400, 11), (210, 1), (750, 10), (1500, 9), (2260, 8), (549, 2), (2740, 7), (3120, 6), (796, 3), (1090, 5), (459, 4)],
             # the share stage's lead capacitor (C0G), the same at every position. E: what a deck of its own switched to it until 2026-12-27; nothing now, the lag network (Rlag, Clag) holds the loop
             Cfix=47e-12, E=[0.0] * 12,
             ceil1=(["TLHR5400", "TLHR5400", "D1N4148"], ["TLHR5400", "TLHR5400", "D1N4148"]),       # up / down strings to ground
             ceil2=(["TLHR5400", "TLHR5400", "D1N4148", "D1N4148"], ["TLHR5400", "TLHR5400", "TLHR5400"]))
CLIP_TOP = len(CLIPS["E"]) - 1   # the last position; every loop over the switch goes by it
def clip_r0(): return CLIPS["R0"]
def clip_r0s(): return CLIPS["R0s"]
def clip_decks():
    """what the switch puts in the circuit at every position: [dict(A, B, C, D ohms, E farads, beside the fixed Cfix)]"""
    o = [dict(A=0.0, B=0.0, C=0.0, D=0.0, E=e) for e in CLIPS["E"]]
    for k in "ABCD":
        t = 0.0
        for r, pos in CLIPS[k]: t += r; o[pos][k] = t
        if sorted(p for _, p in CLIPS[k]) != list(range(1, CLIP_TOP + 1)): raise ValueError(f"deck {k} doesn't feed every position once")
    return o
def clip_gains(pos):
    """dB at a position, against position 0: the pad's, the share stage's, the drive stage's own gain, and the trim (the drive with deck D's loss)"""
    d = clip_decks()[pos]; db = lambda x: 20 * math.log10(x); c = CLIPS; dr = db(1 + d["C"] / c["Rg"])
    return -db(1 + d["A"] / c["R0"]), db(1 + d["B"] / c["R0s"]), dr, dr - db(1 + d["D"] / (c["Rd"] + c["Rc"]))
def clip_steps():
    """[(deck A's ohms, the drive stage's own gain, dB)] for every position"""
    return [(d["A"], clip_gains(k)[2]) for k, d in enumerate(clip_decks())]

# ------------------------------------------------------------------ Shade
SHADE = dict(f0=3162.0, Q=1.0, R1=22e3, Rf=22e3, Rtop=9.53e3, Rbot=220.0, Rg=1e6,
             rhp_f=1500.0, Ratt=2.2e3, Rrel=150e3, Cenv=1e-6, Voff=-3.2, Amax=2.2, Cin=1e-6)   # (2026-12-14) Cin: film, 63 V, ahead of the Shade pot
# (2026-12-23; ruled 2026-12-15: F or V replaces the chain above) F, feedback: the side chain reads the band at the summer's own output, after the
# cut, so more input can only flatten the band, never pull it down (today's fell up to 1.4 dB per dB and swelled back 4.5 dB: keyed ahead of Gain,
# about 5 dB of envelope swept the whole cut). The parts are the same but for five values and three parts:
#   key: CHP from so. Rectifier gain (RFW5 340k), its output held at about 2.3 V by a red LED + 1N4148 across RFW5: the envelope's ceiling
#   is set by those parts, not by an op-amp's rail. Release 30 ms (Rrel 30.1k; 150 ms outlived the band and let it swell back).
#   law: the cut starts at a low level and takes 10-14 dB of envelope to complete (offset stage's gain 1.5, was 2.2), so it is clear from Gain 3 on the
#   four DIs, little at Gain 1, and at Gain 3 to 5 more on hard picks than on soft ones.
#   rest: the VCR rests 0.05 V below ITS OWN pinch-off (vc = 2 Vp - 0.1), set by the trimmer TQ5 (2k between 5.11k from +15 V and 499 to ground) from
#   the Vp reading made when the part was accepted. With one fixed rest a |Vp| 0.35 part starts 5 dB late and a 1.04 part cuts 4 dB at rest.
#   VCR: Rbot 576 and 680 ohm in series with the JFET, so its spread (0.4-1.5k when on) moves the full cut by about 3 dB at 3.15 kHz over the window.
#   pot: 2k linear with 1.5k from its wiper to its top (2026-12-24; was 5k linear, whose last step was 4 to 6 times its smallest: the 10.1k behind it steepens the end; before that
#   10k reverse audio, whose third quarter did 0.8 dB at Gain 3).
SHADE_OLD = dict(SHADE)
SHADE = dict(SHADE, key="so", rect=340e3, clamp=True, rect_d="BAV199", Rrel=30.1e3, Amax=1.5, trim=dict(Rt=5.11e3, P=2e3, Rb=499.0, under=0.1), Rbot=576.0, Rser=680.0, pot=2e3, load=1.5e3)
if _os.environ.get("RH_SHADEPOT"): _p, _l = _os.environ["RH_SHADEPOT"].split(","); SHADE.update(pot=float(_p), load=float(_l))   # a study: the pot and the resistor from its wiper to its top (0: none)
if _os.environ.get("RH_SHADE") == "old": SHADE = SHADE_OLD
# rhp_f sizes the side chain's shunt resistor alone: RHP = 1 / (2 pi rhp_f 10 nF) -> 10.7k (E96). It is NOT the side chain's corner:
# RHP sits in parallel with the precision rectifier's two virtual-ground inputs (10k and 20k), 4.1k in all, so the high-pass the
# rectifier sees is at about 3.9 kHz (labeled hp_f = 1500 until 2026-12-08; the parts and the behavior are unchanged, and the
# Dec 6 threshold calibration was made in SPICE with this circuit)

# ------------------------------------------------------------------ reverb: an Accutronics Type 9 tank (16.75 in, three coupled spring
# pairs), input code F (1,925 ohm at 1 kHz for Types 8/9), output code B (2,575 ohm), decay code 3 (long, 2.75-4 s): 9FB3C1B.
# Coil inductances from those impedances (mostly inductive at 1 kHz); DC resistances scaled from the Type 4 coils' published
# 200 ohm (F in, B out) by the impedance ratio: assumptions. Nominal drive / claimed output: Type 4 F 2.0 mA RMS, output B 6.5 mV
# (Elliott, sound-au.com, from Accutronics' tables), used for Type 9 too.
# (2026-12-15) The maker's own table (Accutronics application notes, input/output transducer chart) gives the DC resistances: input
# F 200 ohm, 1700 turns, nominal drive 2.0 mA at 1 kHz (3.4 ampere-turns; every input code is 3.4-3.5 A-T), and output B 200 ohm,
# the same bobbins for Types 4 and 9. Rin / Rout were 261 / 229 (scaled guesses) until then; L from the 1 kHz impedances.
TANK = dict(Lin=0.305, Rin=200.0, Lout=0.409, Rout=200.0, i_rated=2.0e-3, v_rated=6.5e-3)
REV_OLD = dict(Rdv1=10e3, Rdv2=10e3, Rdrv=47.0, Rload=100e3, Rg=1e3, Rf=200e3, Cf=110e-12, Pot=10e3, Rlf=(3.9e3, 100e3))
# (2026-12-15, the reverb ruling) The 10k / 10k divider alone did not keep the coil near the tank's nominal 2 mA drive: at the hot
# corner with Reverb 10 a sustained 82 Hz at the level playing reaches (RD 3.3 V peak) drew 7.92 mA RMS, and RR would have wanted
# 13 V peak. The excess is all low: a voltage-driven coil (200 + 47 ohm, 0.305 H; the maker's DC resistance) draws its largest
# current at low frequencies, where RR's gain is also flat. So the send has a second-order (Butterworth) high-pass at 150 Hz, built around RD as a
# unity-gain Sallen-Key (Chp x 2, Rhp1 from the caps' junction to RD's output, Rhp2 from RD's + input to ground; fitted with the
# divider's 5k source to within 0.36 dB of the ideal 40-2000 Hz). RR's gain is unchanged (201), so the wet sound above about 400 Hz
# is today's; what moves is the wet's low end (-8.3 dB at 100 Hz, -1.0 dB at 200 Hz on the chord set) and with it the wet's total level
# (-3.1 dB, all of it below 300 Hz; DESIGN.md, "Reverb send"). Making that level up (RR 201 -> 275) was tried and left the wet 2.5 dB brighter above 400 Hz:
# further from today's. work/inblock/rvb.py; RH_RVB=old: before.
# The tank's sensitivity (6.5 mV RMS out for 2 mA in, a Type 4 figure) and input impedance are assumptions: RR's gain, the coil
# currents and RR's headroom all rest on them, and they are bench checks on the bought tank before RR's gain resistor is fixed.
REV = REV_OLD if _os.environ.get("RH_RVB") == "old" else dict(REV_OLD, Chp=10e-9, Rhp1=68.1e3, Rhp2=158e3)
# (2026-12-15, ruled) the quiet recovery: RR sets the wet hiss, so the quieter part is fitted whatever the send: OPA1655 (4.3 nV/rtHz
# against the OPA2134's 8) with its gain network scaled down tenfold for the same gain (201) and the same 7.2 kHz pole, so its own
# resistors' noise falls with it. RH_RRQ=old keeps the OPA2134 and 1k / 200k / 110 pF.
if REV is not REV_OLD and _os.environ.get("RH_RRQ") != "old":
    REV = dict(REV, Rg=100.0, Rf=20.0e3, Cf=1.1e-9, rr_part="OPA1655")
# (2026-12-25, DESIGN.md "Reverb: how loud") one 10k linear gang instead of two in a row (they left the wet 28 LU under the dry at Reverb 5), and 10 dB more wet: "lift", the send raises
# the highs and the recovery the lows by as much; the tank with input code E (800 ohm at 1 kHz, 58 ohm DC, 1,100 turns, 3.1 mA nominal), which takes a third less voltage for the same
# ampere-turns: 9EB3C1B. RH_REV=old: before
if REV is not REV_OLD and _os.environ.get("RH_REV") != "old":
    TANK = dict(TANK, Lin=0.127, Rin=58.0, i_rated=3.1e-3)
    REV = dict(REV, Rdv1=13.7e3, Rdv2=7.5e3, Rg=110.0, Rf=8.45e3, Cf=2.7e-9, lift=dict(Rf=3.32e3, Rg=1.0e3, Cg=100e-9, Rl=35.7e3, Cl=12e-9), Rs=499.0, Rload=332e3, Rwp=1e6)
MIX = dict(Rd=10e3, Rr=10e3, Rf=10e3, Cin=4.7e-6)   # (2026-12-14) Cin: film, 63 V, in series with each input (3.4 Hz): no DC from the Clip chain on MX
if REV.get("lift"): MIX = dict(MIX, Rr=5.76e3, Rf=5.76e3, make=dict(Rf=909.0, Rg=1.24e3, part="OPA1655", Lf1=1.8e3, Lf2=120e3, Rtop=511.0))   # (2026-12-25) the mixer runs 4.8 dB lower, dry and wet, so that a loud chord with Reverb 10 cannot clip it; "make", between the Master's two gangs, gives it back. Rtop, above each gang (2026-12-27): Master 10 drives the last J201 pair as 9.5 did, 3 dB less, so that a harder pick doesn't come out quieter
MASTER_CIN = 220e-6   # (2026-12-14) bipolar electrolytic, 25 V, ahead of the Master cascade
MASTER_POT = 10e3   # Alpha RV16 dual B10K, cascaded, MASTER_LF on the two wipers (its next stage is the J201 gate's 1M leak)
MASTER_LF = (2.2e3, 120e3)

# ------------------------------------------------------------------ power: J201 pair -> LM3886 with current feedback
# (2026-12-17) the LM3886's card in spice/models.lib: "LM3886" (the sheet's typical 50 mA quiescent) or the named corner
# "LM3886_IQMAX" (the sheet's 85 mA maximum, SNAS091C). Its iq is read from the card (netlist.pa_iq()), never entered twice.
PA_CARD = _os.environ.get("RH_PA_CARD", "LM3886")
DRV = dict(Rleak=1e6 if Q2_BEFORE else 680e3, Cc=10e-9, Rd=6.8e3, Rt=37.4e3, Cout=0.47e-6, Rin=22.1e3)
# (2026-12-23) both pairs' tails split, with a capacitor to ground at the split: the -15 V regulator's noise (LM337, SLVS047L section 7.5: 0.003 % of
# Vout rms, 10 Hz-10 kHz, no ADJ capacitor named) reached the speaker with about +20 dB of gain through the driver's tail. The small part sits at the rail:
# the less voltage across it, the less a burst's change of mean tail current leaves on the capacitor (the current is still set by the whole tail, 37.4k and 56k).
TAIL = dict(drv=(36.8e3, 562.0, 100e-6), clip=(55.2e3, 787.0, 100e-6))   # (2026-12-23, ruled final: DESIGN.md "What a loud note leaves behind")
if _os.environ.get("RH_TAIL") == "off": TAIL = {}
elif _os.environ.get("RH_TAIL") == "t10": TAIL = dict(drv=(33.2e3, 4.22e3, 10e-6), clip=(49.9e3, 6.04e3, 10e-6))   # (2026-12-23, before: comparisons)
elif _os.environ.get("RH_TAIL") == "t47": TAIL = dict(drv=(33.2e3, 4.22e3, 47e-6), clip=(49.9e3, 6.04e3, 47e-6))   # (the memory check's control: must fail)
elif _os.environ.get("RH_TAIL") == "t33": TAIL = dict(drv=(35.7e3, 1.69e3, 33e-6), clip=(53.6e3, 2.37e3, 33e-6))   # (comparisons)
# (2026-12-10, the post-note infrasonic fix at the hot corner) Cc 100 nF -> 10 nF (into the 1M leak: 15.9 Hz) and Cout 4.7 uF ->
# 0.47 uF film (into 22k: 15.4 Hz). Hard playing leaves a slow (1-3 Hz) offset at the Master wiper (the upstream stages clip
# asymmetrically into their coupling caps; SPICE: +0.27 V there 0.1 s after the stop at Gain/Master/Treble/Bass/Sag 10), and the
# saturated pair turns it into a duty-cycle shift that Cout stored; with both corners at 1.5-1.6 Hz the speaker got one slow lobe
# after every hard note (-18 to -24 dB re the playing). At 15-16 Hz the two poles take ~30 dB off a 2 Hz lobe and cost 0.3 dB at
# 82 Hz (low E), 1.2 dB at 41 Hz.
# (2026-12-09, approved) the driver pair runs from the regulated rails: drains from VJ (22 V), tail to the -15 V through Rt. Until
# then the drains came from the sagged + rail through 220 ohm / 470 uF and the tail (68k) went to the sagged - rail: the pair's
# single-ended output (AC-coupled into the LM3886 at gain 21) followed the rails, and after every note SPICE showed a 10-20 Hz swing
# at the speaker 10-13 dB under the playing (up to 2.9 V peak), even at Sag 2. Sag now takes current out of this pair's tail (SAG, above).
# Rt 37.4k keeps the tail current: 0.407 mA (it was 0.403 mA at the idle rail; 38.3k would give 0.397).
# (2026-12-17, the design review's ruling: a regulator's own current is a part's current, so it is in the netlist) the +-15 V
# regulators' program dividers: R1 from OUT to ADJ, R2 from ADJ to ground, Vout = 1.25 V (1 + R2/R1) + IADJ R2.
# LM317 (TI SLVS044Z): VREF 1.25 V typ (1.2-1.3), IADJ 50 uA typ (100 max), minimum load 3.5 mA typ (10 max at 40 V across);
# LM337 (TI SLVS047L): VREF -1.25 V typ (-1.213 to -1.287), IADJ 65 uA typ (100 max), minimum load 2.5 mA typ (10 max at 40 V).
# R1 240 ohm (the sheets' typical application), R2 2.61k (E96): +14.98 V and -15.01 V typical; each divider carries 5.26 mA, which
# with the op-amps' draw keeps both parts far above their minimum load. R1 and R2 are 1 % metal film, 0.25 W. The ADJ currents
# come from each regulator's input and are added to its draw in netlist.reg_draw(). The LT3014B's divider (the +22 V rail) is
# owed: its sheet was not reachable on 2026-12-17; its current (tens of microamps) is not yet in the netlist.
# each op-amp's supply current per amplifier (A): its card's (typical), and the sheet's highest: OPA2134 at 25 C (its Fig. 5-19 stays under it hot), OPA4140 and OPA1655 -40 to +125 C, OPA1642 at 25 C (Fig. 24)
IQ_TYP = dict(OPA2134=4e-3, OPA4140=1.8e-3, OPA2140=1.8e-3, OPA1642=1.8e-3, OPA1655=3.9e-3)
IQ_MAX = dict(OPA2134=5e-3, OPA4140=2.7e-3, OPA2140=2.7e-3, OPA1642=2.3e-3, OPA1655=5e-3)
REG_ADJ = dict(r1=240.0, r2p=2610.0, r2n=2610.0, iadj_p=50e-6, iadj_n=65e-6)
# (2026-12-17) REG_DRAW, the regulators' input currents, is no longer a constant here: netlist.reg_draw() takes it from the ideal-rail
# netlist's operating point (ngspice .op, cached on the hash of the netlist's sources), so an op-amp added anywhere moves it at once.
# The constant it replaces (1.08 / 76.1 / 64.9 mA, 2026-12-09) was 19-22 % low on the +-15 V rails by 2026-12-16 (verify/regulators.py).
# (2026-12-09) the +22 V LDO's tap: a half-wave charge-pump doubler on one half of the secondary (Cp from xa; a diode from ground;
# a diode into C through R), about twice the winding's crest, so even the crest's own sag under full load (-10 % mains) leaves
# ~20 V over the rail; at +10 % mains, idle, it stays under the LT3014B's 80 V. It carries only the JFET rail's ~1 mA. R limits
# the power-on surge. Cp 47 uF / 50 V, C 220 uF / 100 V.
JTAP = dict(D="D1N4007", Cp=47e-6, R=47.0, C=220e-6)
# (2026-12-09) the LT3014B's own capacitors, at its pins: its datasheet asks for at least 0.47 uF with ESR 3 ohm or less on OUT
# (the 1000 uF sits behind 100 ohm, which the regulator sees as 100 ohm of ESR: outside that range, an oscillation risk) and warns
# that X5R/X7R lose capacitance under DC bias. The part: TDK C3225X7R2A225K230AB (2.2 uF / 100 V X7R, 1210). Its own reference
# curves: 1.82 uF at 22 V DC (1.87 at 20, 1.75 at 25); with -10 % tolerance and X7R's -15 % over temperature still ~1.4 uF, about
# 3x the 0.47 uF floor. ESR 0.75 ohm at 1 kHz, 65 mohm at 10 kHz, 10 mohm at 100 kHz, 3 mohm at 1 MHz: under 1 ohm from 1 kHz up,
# so far inside the 3 ohm limit wherever the regulator's loop crosses over. 1 uF / 100 V X7R on IN (e.g. TDK C3216X7R2A105K160AA).
LDO_CAPS = dict(Cout=2.2e-6, Cin=1e-6)
VJ_RC = (100.0, 1000e-6)   # after the LT3014B, to the JFET loads (not in the netlist: the rail is modeled ideal; 0.11 V drop at 1.1 mA)
# (2026-12-23) the regulators' output noise, V per root Hz, flat, from their sheets: LM317 (TI SLVS044Z) and LM337 (SLVS047L) 0.003 % of Vout rms over 10 Hz to
# 10 kHz, both sheets' only (typical) figure. LT3014B: 115 uVrms over 10 Hz to 100 kHz, taken as the figure at its 1.22 V reference and so scaled by 22 / 1.22 (the
# pessimistic reading: a divider without a bypass capacitor multiplies the reference's noise).
REG_NOISE = dict(P=3e-5 * 15 / 1e4 ** 0.5, N=3e-5 * 15 / 1e4 ** 0.5, J=115e-6 * VJ / 1.22 / 1e5 ** 0.5)
PA = dict(Rf=20e3, Rg=1e3, Cg=50e-6, Rsense=0.22, Rin_ser=1e3, Cin=220e-12, Zr=10.0, Zc=470e-9)
# (2026-12-15; ruled 2026-12-16) the infrasonic high-pass ahead of the power stage: a unity-gain Sallen-Key on an OPA2140 (OPA1642 until 2026-12-25) between Q4's
# drain and RPAI, 30 Hz Butterworth (Q 0.707). CO4 becomes its first capacitor (C1, 270 nF PP) and RIN4 its resistor to ground (R2, kept
# at 22k so Q4's load is as before); C2 (470 nF PP) and R1 (7.68k, to the op-amp's output) set the corner and Q. 82 Hz +0.003 dB, 40 Hz
# -0.87, 20 Hz -6.6, 10 Hz -15.4 against the old CO4 into RIN4. The infrasonic total at hot +12 is 1.54 V against 2.25 V (1.70 V at the
# 5 % capacitor corner). Its cost on the declared power clipper (DESIGN: breakup begins 0.2-0.3 of a Master unit earlier, every audible
# measure inside its threshold) is ruled accepted. With the stage, RPAI is driven from the op-amp's output, so RPAI goes to 20k (with
# CPAI 68 pF C0G: the input filter's corner stays ~117 kHz, where RIN4's source impedance put it). Its DC resistance then matches the
# LM3886's 20k feedback resistor again, so the chip's bias current adds no offset: worst-case speaker DC is ~17.5 mV, as before, against
# ~35 mV with 1k. The hiss at the speaker is unchanged from the stage-less circuit (+0.00 dB(A) at defaults, G10 M10 and hot).
# RH_PAHP: unset or "staged" = this; "off" = the stage-less circuit (CO4 470 nF into RIN4, RPAI 1k / CPAI 220 pF, the comparisons);
# "C1,C2,R1" = a screen (RH_PAHP_PART the op-amp). RH_PAI = "R,C" overrides RPAI / CPAI.
# (2026-12-23) the offset corner (netlist.offsets): the LM3886's input offset voltage 10 mV, bias current 1 uA and offset current 0.2 uA at most (SNAS091C, electrical
# characteristics); the OPA2140's input offset 0.22 mV at most from -40 to 125 C (SBOS498F). Rf's foot is on a capacitor, so all of it reaches the speaker at a gain of 1. There is no servo.
OFFSET = dict(pa=10e-3, ph=0.22e-3, ib=1e-6, ios=0.2e-6)
# (2026-12-24) the offset trimmer: a 100k multi-turn across the regulated +-15 V, its wiper through 10M to the foot of RPG. That node stands on 100 uF, so nothing of the rails gets in and the trimmer's
# current can only go through RPG and RPF: +-1.5 uA x 20k = +-30 mV at the speaker, against 16.9 mV with every offset at its maximum. w: the wiper, 0 to 1 (0.5: no current).
OFFSET_NULL = None if _os.environ.get("RH_OFFNULL") == "off" else dict(R=100e3, Rw=10e6, w=float(_os.environ.get("RH_OFFNULL", 0.5)))
PAHP_STAGED = dict(C1=3.3e-7, C2=8.2e-7, R1=3090.0, part="OPA2140")
PA_IN_STAGED = dict(Rin_ser=20e3, Cin=68e-12)
_pahp = _os.environ.get("RH_PAHP", "staged")   # (2026-12-16: staged; "off" for the comparisons)
if _pahp == "off": PAHP = None
elif _pahp == "staged": PAHP = dict(PAHP_STAGED)
else:
    _c1, _c2, _r1 = (float(x) for x in _pahp.split(","))
    PAHP = dict(C1=_c1, C2=_c2, R1=_r1, part=_os.environ.get("RH_PAHP_PART", "OPA2140"))
if PAHP: PA = dict(PA, **PA_IN_STAGED)
if _os.environ.get("RH_PAHP_R2"): DRV = dict(DRV, Rin=float(_os.environ["RH_PAHP_R2"]))   # (tolerance runs: RIN4, the stage's R2)
if _os.environ.get("RH_PAI"):
    _r, _c = (float(x) for x in _os.environ["RH_PAI"].split(",")); PA = dict(PA, Rin_ser=_r, Cin=_c)

# (2026-12-16; the design review's ruling) the output network and its correction, one change. The LM3886's current feedback takes its foot
# from the 0.22 ohm sense resistor in the load's return, so a low or capacitive load raises the feedback fraction: idle into 2 ohm the
# noise gain is 7.0, into 100 nF of cable 1.4-7.2 at MHz, into a short 1.0, against TI's floor of 10 (SNAS091C p. 21). The sheet's own
# remedy (p. 22, "Reactive Loading": 10 ohm in parallel with an inductor) between the chip (after the Zobel and the voltage feedback's
# take-off, after the speaker switch) and the jack: above the audio band the load current, and with it the current feedback's share, falls
# whatever is plugged in. Air-cored (no saturation at the chip's current limit): Jantzen 000-0060, 0.030 mH +-1 % (sized on +-3 %),
# 0.040 ohm, 1.60 mm (14 AWG), OD 30 / 25 mm, 87 g (Jantzen's Air Core Wire Coil list). Every load row is at least 10.5 with a 2 MHz chip
# at -3 % (work/inblock/outlr_size60.log); phase margin 60.5 deg or more on Figure 49's fitted open loop (fig49loop.log). First sized as
# 000-0171 (0.033 mH, 0.070 ohm, 18 AWG, 23 g); re-rated (R7) because a hot-to-chassis short, with the chip cycling on its thermal
# limit, could put ~2.9 W in that small coil (1.7 W in this one). The correction ahead of the chip: the infrasonic stage's op-amp becomes
# a shelving non-inverting stage (RPHF from its output to its - input, RPHG + CPHG from there to ground): +0.17 dB above its 2.6 kHz
# corner, unity at DC and at the stage's 30 Hz corner. Into the amp's own speaker the pair holds today's response within 0.043 dB from
# 62 Hz to 10 kHz (outvoice.log). RH_PAOUT = "off": neither (the comparisons); "coil" / "shelf": one alone (the decomposition).
PA_OUT_STAGED = dict(L=30e-6, DCR=0.040, R=10.0)
PAHP_SHELF_STAGED = dict(Rf=604.0, Rg=51.1e3, C=1.2e-9)   # (2026-12-16: refit for 000-0060, outlr_fitsk60.log; was 47k / 1.5 nF for 000-0171)
PA_OUT = PAHP_SHELF = None
_paout = _os.environ.get("RH_PAOUT", "on")   # (2026-12-16: staged; "off" for the comparisons)
if _paout != "off":
    if _paout != "shelf": PA_OUT = dict(PA_OUT_STAGED)
    if PAHP and _paout != "coil": PAHP_SHELF = dict(PAHP_SHELF_STAGED)

# ------------------------------------------------------------------ speaker: Jensen C12N 8 ohm (Jensen's T/S sheet)
SPK_TS = dict(Re=6.05, fs=113.0, Qms=7.52, Qes=1.18, Le=0.9e-3)
def speaker_network():
    """Re, a lossy voice-coil inductance (Le split: 0.5 mH plus 1 mH || 20 ohm: assumed, gives ~11 ohm at 1 kHz), and the
    motional parallel RLC from the T/S parameters: Res = Re Qms/Qes, Cmes = Qes/(2 pi fs Re), Lces = 1/((2 pi fs)^2 Cmes)."""
    t = SPK_TS; w = 2 * math.pi * t["fs"]
    cmes = t["Qes"] / (w * t["Re"]); lces = 1 / (w * w * cmes); res = t["Re"] * t["Qms"] / t["Qes"]
    return dict(Re=t["Re"], L1=0.5e-3, L2=1.0e-3, R2=20.0, Res=res, Lces=lces, Cmes=cmes)

# ------------------------------------------------------------------ knob laws
def lin(k): return min(max(k / 10.0, 0.0), 1.0)
# every pot but Treble and Bass is a stocked linear part, Taiwan Alpha RV16 (16 mm), B taper

# (2026-12-27) Bass has a made-to-order taper (Vishay P11A, 25k): on the stocked audio taper 62 % of the knob's change lay in 5-10 (limit 60). Percent of the track at 0, 1 .. 10; between them a monotone cubic
# (Fritsch-Carlson, as scipy's PchipInterpolator). Its default, 3.3, is the place on the track where 4 stood (12 %): the default sound stays.
# Treble has one too (Vishay P11A, 100k): with a linear pot 55 % of the knob's change lay in 0-2.5. Its default, 7, is the place on the track where 6 stood (59.6 and 60 %).
TONE_TAPER = dict(treble=(0.0, 2.5, 5.6, 11.1, 19.8, 31.5, 45.1, 59.6, 73.8, 87.4, 100.0),
                  bass=(0.0, 3.0, 6.4, 10.6, 15.7, 22.0, 30.0, 40.5, 54.5, 73.5, 100.0))
def _slopes(y):
    n = len(y); d = [y[i + 1] - y[i] for i in range(n - 1)]; m = [0.0] * n
    for i in range(1, n - 1): m[i] = 2 * d[i - 1] * d[i] / (d[i - 1] + d[i]) if d[i - 1] * d[i] > 0 else 0.0
    for i, a, b in ((0, d[0], d[1]), (n - 1, d[-1], d[-2])): e = (3 * a - b) / 2; m[i] = 0.0 if e * a <= 0 else 3 * a if a * b <= 0 and abs(e) > abs(3 * a) else e
    return tuple(m)
_TT_D = {q: _slopes(v) for q, v in TONE_TAPER.items()}
def ttap(knob, k):
    """the fraction of the track at knob k (0-10) on its TONE_TAPER"""
    x = 10 * lin(k); i = min(int(x), 9); u = x - i; y, m = TONE_TAPER[knob], _TT_D[knob]
    return ((1 + 2 * u) * (1 - u) ** 2 * y[i] + u * (1 - u) ** 2 * m[i] + u * u * (3 - 2 * u) * y[i + 1] + u * u * (u - 1) * m[i + 1]) / 100

DEFAULTS = dict(gain=8.0, treble=7.0, bass=3.3, shade=5.0, clip=0.0, sag=3.0, master=5.3, reverb=0.0)

LEGACY = {"volume": "gain"}     # old knob names still accepted (the Gain knob was called Volume until 2026-12-07)
def knobs(kn=None):
    """the full knob set: DEFAULTS, then kn, with legacy names mapped to the current ones"""
    kn = dict(kn or {})
    for old, new in LEGACY.items():
        if old in kn:
            v = kn.pop(old)
            if new in kn and kn[new] != v: raise ValueError(f"knob set has both {old!r} ({v}) and {new!r} ({kn[new]})")
            kn[new] = v
    return dict(DEFAULTS, **kn)

def pots(kn):
    """the wiper fractions / rheostat values each knob sets"""
    k = knobs(kn)
    return dict(
        treble=ttap("treble", k["treble"]),   # 100k, TONE_TAPER, fraction from the bottom end
        bass=ttap("bass", k["bass"]),         # 25k, TONE_TAPER, as a rheostat (the stack was re-centered on 25k, 2026-12-09: STACK)
        gain=lin(k["gain"]),                  # Alpha dual B10K cascade + GAIN_LF
        shade=lin(k["shade"]),   # linear: how much of the 2-5 kHz band the VCR can take out
        clip=clip_steps()[int(round(min(max(k["clip"], 0.0), CLIP_TOP)))][0],   # the stepped switch: decks A and B (ohms)
        clip_step=int(round(min(max(k["clip"], 0.0), CLIP_TOP))),                 # the switch's position
        sag=lin(k["sag"]),                    # Alpha B10K, the droop amplifier's feedback (SAG)
        master=lin(k["master"]),              # Alpha dual B10K cascade + MASTER_LF
        reverb=lin(k["reverb"]),              # Alpha dual B10K cascade + REV Rlf (into the mixer's 10k)
    )

# (2026-12-09, verify/power_cycle.py) The LM3886's mute hold, plain parts. Without it the power-on transient (the +22 V rail and
# the op-amps coming up through the coupling capacitors into the power amp) put +16 V DC on the speaker for 0.3 s and swung it to
# -9 V; the part's own under-voltage protection releases long before the preamp settles (|V-| > 9 V within ~20 ms).
#   mute supply: two 1N4148 from the secondary's ends (full wave, negative) into 4.7 uF with a 10k bleed: about -24 V, gone ~0.1 s
#                after the mains stops;
#   delay:       1M from the mute supply into 10 uF (~10 s), the base of a 2N3906 emitter follower whose collector returns to the
#                mute supply; pin 8 draws its current through 10k into the emitter; un-mute (0.2 -> 0.5 mA) ~2.7-3.2 s after power-on
#                (4.7 uF un-muted at 1.5 s, while the hot preamp's settling still put 0.3 V on the speaker at Gain / Master 10);
#   release:     a 1N4148 from the mute supply to the delay capacitor, so the delay node follows the mute supply up when the mains
#                stops (muted within ~0.3 s, ahead of the +-15 V regulators dropping out ~1.3 s after the mains stops).
# (2026-12-23) the protection's transistors and leakage at 70 C (DESIGN.md "The protection at 70 C"; the family's rule). The MMBT5551's sheet allows
# 3.2 uA of collector-base leakage at 70 C: into this chain's megohms that lit the switch's LED in the off and the latched state. BC846B / BC856B (15 nA
# at 25 C, 0.12 uA at 70 C, 65 V) everywhere, and the resistors those leakages flow through brought down. RH_PROT=old: before (comparisons).
PROT = dict(npn="BC846B", pnp="BC856B", rect="D1N4007", rf=22e3, cf=47e-6, rl=432e3, cl=2.2e-6, rb=392e3, hold=dict(R=1e6, C=0.47e-6, Rbe=270e3), rscb=511e3, rqc=220.0, rsm=280e3, rbld=40.2e3, rshb=48.7e3, csm=10e-6)
if _os.environ.get("RH_PROT") == "old": PROT = dict(npn="Q2N5551", pnp="2N3906", rect="D1N4148", rf=47e3, cf=22e-6, rl=1e6, cl=2.2e-6, rb=2.2e6, hold=None, rscb=4.7e6, rqc=150.0, rsm=4.7e6, rbld=1e6, rshb=1e6, csm=2.2e-6)
# onsemi BC846ALT1/D rev. 21 (September 2026), BC856ALT1/D rev. 18 (November 2026): VCEO 65 V, VCBO 80 V, VEBO 6 / 5 V, 100 mA; hFE 150 typ at 10 uA, 200 min
# (PNP 220) / 290 typ at 2 mA. The sheets print no card: the family's Gummel-Poon fit to those points (BF, ISE, IS from VBE at 2 mA, CJC the Cob maximum).
PROT_MODELS = """.model BC846B NPN(Is=16.4f Xti=3 Eg=1.11 Xtb=1.5 Vaf=100 Bf=350 Ne=1.5 Ise=54f Ikf=0.1 Br=4 Rb=10 Rc=1 Cjc=11.4p Mjc=0.35 Vjc=0.75 Cje=12p Mje=0.35 Vje=0.75 Tf=1.6n)
.model BC856B PNP(Is=16.4f Xti=3 Eg=1.11 Xtb=1.5 Vaf=100 Bf=350 Ne=1.5 Ise=54f Ikf=0.1 Br=4 Rb=10 Rc=1 Cjc=11.4p Mjc=0.35 Vjc=0.75 Cje=12p Mje=0.35 Vje=0.75 Tf=1.6n)
"""
def _mute_netlist(pin8):
    return (f"DM8A mn xa {PROT['rect']}\nDM8B mn xb {PROT['rect']}\nCM8N mn gp 4.7u\nRM8N mn gp 10k\n"
            "RM8D mn mc 1Meg\nCM8D mc gp 10u\nDM8R mn mc D1N4148\n"
            f"QM8U mn mc me {PROT['pnp']}\nRM8U {pin8} me 10k\n")
PA_MUTE = dict(netlist="_mute_netlist", desc="BC856B follower from a 1M / 10 uF delay on a fast negative mute supply; 10k to pin 8")

# (2026-12-10, the lead: the family's plain-part speaker protection; verify/dc_protect.py, verify/dc_detect.py) The family's shared
# speaker switch (spice/speaker_switch.py, vendored unchanged from the family's amp-blocks/speaker_switch, sha256 c22b4d0d...; it
# passed its full matrix on UH-20, the lead's ruling of 2026-12-10): two Infineon IRLB4030PbF back to back (common source) in the
# speaker's hot lead, floated by a Vishay VOM1271 photovoltaic driver, a Vishay SMBJ33CA across them for the inductive break (chosen
# for the 30.0 V reservoir at +10 % mains). The switch sits after the Zobel and the voltage-feedback take-off (single-throw; the
# global feedback at its amp side), and outside the current-sense loop: the 0.22 ohm sense resistor stays in the speaker's return,
# so with the switch open the LM3886 runs on its voltage feedback alone. The VOM1271's LED is fed from C_RES+ through RLED (1.5k
# 1 W: 14.9-18.5 mA over +-10 % mains) and sunk by the block's "rickhouse" protection, which is this amp's own detector and delay:
#   DC detector: 47k from the LM3886's output into a 22 uF bipolar electrolytic (1.03 s). Positive offset: an MMBT5551 base-to-filter
#                with a 1N4148 in its emitter; negative: a second MMBT5551 emitter-to-filter / base-to-ground (common-base). Both
#                collectors pull the Darlington's base down. The common-base leg must sink the base feed's whole current through
#                the 47k, so the feed is 2.2M (with 220k the negative trip sat near -4.4 V). The block's verifier: trips from +0.980 V
#                and -1.121 V of DC (VGS < 1 V), at beta 242.6 / 100 / 300.
#   turn-on delay: 1M from C_RES+ into 2.2 uF film (2026-12-16; was 100k / 22 uF), 2.2M into the Darlington's base (MMBT5551 x 2, 100k bleed on the output device).
#                The Darlington turns on when the delay node is ~1.3 V up, so the switch closes 0.16-0.24 s after the rail appears;
#                the LM3886's mute hold (above, ~3.1 s) keeps the power-on quiet.
#   Every transistor is an MMBT5551 (160 V VCEO, the family's >= 80 V rule; Fairchild's model from its data sheet).
# The earlier relay (Omron G5LE-1A-G) is gone: its 35 VDC rating could not be confirmed and its 100 mOhm contact fails the family's
# 50 mOhm rule. The block's reference card (models() default) is used; its opt-in smooth W1 / S1 variant is not. Whole-amp
# transients with the switch run Hanwell's gear set at a 2 us cap (DESIGN.md: the only set that steps through the abrupt card at
# full length; a smooth-model cross-check on two other gear sets agrees).
# (2026-12-16) the short detector (spice/short_detect.py; DESIGN "Shorted speaker output") empties the turn-on delay's capacitor
# and latches it, so the delay is 1M / 2.2 uF film (the block's 100k / 22 uF would need ten times the charge): the switch closes
# 0.16-0.24 s after the rail appears, still inside the LM3886's mute hold (~3.1 s).
SPK_DELAY = dict(rl=PROT["rl"], cl=PROT["cl"])   # (2026-12-23: 432k)
SPK_RAIL_NOM, SPK_RAIL_HI = 27.3, 30.0   # (V) C_RES+ at rest at nominal mains, and unloaded at +10 % (the reservoirs' 30.0 V)
def _protect_netlist(amp_out="po", spk="pox", ground="0", supply="vpr"):
    """the speaker switch between amp_out (the LM3886's output: feedback and Zobel side) and spk (the speaker's hot end), with its
    protection; the block's node names po / vp / 0 mapped to amp_out / supply / ground"""
    import re, sys as _s
    _s.path.insert(0, _os.path.dirname(_os.path.abspath(__file__))); import speaker_switch as SW
    import short_detect as SD
    det = SW.detector("rickhouse", rled=SW.design(SPK_RAIL_NOM, SPK_RAIL_HI)["rled"], rl=SPK_DELAY["rl"], cl=SPK_DELAY["cl"], rf=PROT["rf"], cf=PROT["cf"], rb=PROT["rb"])
    # (2026-12-23) the power-on hold: 0.47 uF and 1M from the +15 V rail hold QHD on, and with it the Darlington's base down, until about 0.8 s after that rail has come up.
    # The rail is regulated, so nothing the amp plays reaches it; the delay node, the detectors and the latch are as without it (a zener under the Darlington also delayed
    # the closing, but then a trip opened the switch before the delay node was low enough to latch: latch_dc.py). DHD, at the capacitor's own end, empties it as fast
    # as the rail falls: after a short interruption the hold is there again to the extent the rail fell (through the 1M alone it would take a second).
    if PROT["hold"]:
        h = PROT["hold"]; det += f"CHD vp15 hd1 {h['C']:g}\nRHD hd1 hdb {h['R']:g}\nRHDE hdb 0 {h['Rbe']:g}\nDHD 0 hd1 D1N4148\nQHD pdb hdb 0 Q2N5551\n"
    m = {"po": amp_out, "vp": supply, "0": ground}
    det = "\n".join(l if l.startswith("*") else " ".join(m.get(t, t) for t in l.split()) for l in det.strip().splitlines()) + "\n"
    q = re.search(r"\.model Q2N5551 .*?\n(\+.*?\n)*", SW.support_models()).group(0) if PROT["npn"] == "Q2N5551" else PROT_MODELS      # (its D1N4148 is models.lib's own card)
    jack = "spj" if PA_OUT else "spa"      # the speaker's hot terminal (after the output coil when it is fitted)
    fr = SD.fragment("sk", jack, "pdl", vp=supply, **{k: PROT[k] for k in ("rscb", "rsm", "rbld", "rshb", "csm")}) + getattr(SD, "MODELS", "") if _os.environ.get("RH_SHORTDET", "on") == "on" else ""   # (off: diagnostics only)
    # (2026-12-16) RH_SWSMOOTH=1: the block's opt-in smooth W1 / S1 (a solver aid where the reference card stalls; the case records it)
    smooth = _os.environ.get("RH_SWSMOOTH", "0") == "1"
    det, fr = (x.replace(" Q2N5551\n", f" {PROT['npn']}\n") for x in (det, fr))
    return SW.models("typ", smooth=smooth) + q + SW.subckt(SPK_RAIL_HI) + det + f"XSPK la lk {amp_out} {spk} SPKSW\n" + fr
DC_PROTECT = dict(netlist="_protect_netlist", rail_nom=SPK_RAIL_NOM, rail_hi=SPK_RAIL_HI, vgs_on=4.5, vgs_off=1.0,
                  desc="speaker switch (2 x IRLB4030 back to back, VOM1271, SMBJ33CA; amp-blocks/speaker_switch) in the speaker's hot lead; "
                       "22k / 47 uF bipolar DC detector, two BC846B on a BC846B Darlington's base through 392k; 432k / 2.2 uF delay, a power-on hold from the +15 V rail (0.47 uF / 1M, BC846B); RLED 1.5k 1 W; "
                       "the short detector (OPA2134, 6 x BC846B) on the 0.22 ohm sense resistor, latched until the power is cycled")
def part_netlist(part, *a, **k):
    """the netlist text of PA_MUTE or DC_PROTECT, which name their builder function here (names, so the stamp can compare the values)"""
    return globals()[part["netlist"]](*a, **k)
