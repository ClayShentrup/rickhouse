"""The family's speaker-switch block: a short detector (SPDX-License-Identifier: AGPL-3.0-or-later), 2026-12-16, first written for
Rickhouse; written to go into amp-blocks/speaker_switch beside detector() once it is stable here.

What it does: it opens the speaker switch when current flows in the speaker's return while the jack's hot terminal stays near ground,
that is, when the load looks like a short, and holds it open until the power is cycled.

  sense gain     a dual op-amp on the amp's +-15 V: A = +G x v(sns) (non-inverting, RSG2 / RSG1) and B = -G x v(sns) (inverting,
                 RSG4 / RSG3), sns being the top of the return's sense resistor (its foot on ground). G sets the trip current:
                 VBE / (G x Rsense).
  current legs   two BC846B, each base-driven through its own resistor: QSD1 from A (+ current), QSD2 from B (- current); a 1N4148
                 across each base (DSDB1 / DSDB2, anode on ground) holds it above -0.6 V on the other half-cycle, and a capacitor on
                 each base (CSDB1 / CSDB2, with RSDB 2.2 ms) makes a leg need the condition for a couple of milliseconds: the
                 speaker's own current where its voltage crosses zero (a reactive load's instant of low voltage) does not trip it.
                 Their collectors meet at sdc.
  the jack veto  sjv sums the hot terminal (jk, through RSV1) and B (-G x Rsense x I, through RSV3): QSV3 (base on sjv) clamps
                 QSD1's base when sjv is above VBE; QSV4 (common-base, emitter on sjv) clamps QSD2's base when sjv is below -VBE.
                 So a leg conducts only while |v(jk)| < Zt x |I| + V0, Zt = G x Rsense x RSV1 / RSV3 (1.9 ohm) and V0 = VBE x
                 (1 + RSV1 / RSV3) (2.0 V): a short (the jack at I x Rsense) trips, a load above Zt never does, whatever the
                 current, and the veto engages on a 4 ohm load (at 0.9 A) before the legs do (1.1-1.4 A, 70-0 C). The two veto
                 transistors' own base-emitter junctions hold sjv within +-0.7 V.
  the action     sdc pulls the block's delay node (pdl, the turn-on delay's capacitor; "rickhouse" topology) down through RSDC:
                 the Darlington's base feed (2.2M from pdl) collapses, the VOM1271's LED goes dark and the switch opens. pdl's
                 capacitor is also the detector's integrator: the legs must take its charge (2.2 uF from 13-21 V) against the delay
                 resistor's feed before anything happens, so the brief stray currents a real speaker causes do nothing (on recorded hot
                 playing the legs take at most 1.43 uC in any 100 ms, against 30-40 uC to trip) while a short (10-18 mA) empties it in milliseconds.
  the latch      (2026-12-16) the switch stays open until the power is cycled. QSH clamps pdl at its VCE(sat) once pdl is down;
                 QSC (base from pdl through RSCB) holds QSH off while pdl is above 0.65 V. QSH's base is fed from CSM, which charges
                 from the + reservoir (vp) through RSM and empties into it through DSM when the reservoir falls; RBLD (1M) across CSM
                 sets its level to a sixth of the reservoir (time constant 1.8 s). At power-on CSM is empty, and pdl passes QSC's
                 threshold (about 50 ms with RPDL 1M / CPDL 2.2 uF) well before CSM reaches QSH's VBE; latched at the mute hold's
                 release (3.1 s, 24 V reservoir, beta 80, 0 C, the weakest corner) QSH sinks 4.4 times pdl's own feed (3.3 times
                 if latched at 1 s, 4.1 at 2 s; work/inblock/latch_hold.py). The latch lets go once the reservoir has fallen to
                 about 3-4 V: 5-7 s after the mains stops on the power-cycle run's own decay (latch_reset.py; without RBLD it
                 held to about 1.5 V, 10-15 s, at 7.0 times the feed). At the next power-on CSM starts low and the delay runs as
                 usual.
                 A two-transistor thyristor on pdl (tried first) holds it at VEB + VCE(sat), 0.57-0.72 V, where the Darlington still
                 trickles enough LED current to keep the IRLB4030s at 3-7 V of gate drive and the short at 7 A; fed from elsewhere
                 its gate loses the capacitor's integration. Why it latches: a retry closes the switch into a live short, and the
                 IRLB4030s spend milliseconds in their linear region at 19-27 V and up to 3.6 A (the VOM1271 charges their gates over
                 about 30 ms); Infineon's Fig. 8 (IRLB4030PbF rev. 2.1) has its 10 ms and DC lines falling vertically at about
                 10-12 V, so every retry is outside the safe operating area. The opening alone, from fully on, crosses that region
                 in about a millisecond, inside the 1 ms line. Every closing now happens at power-on, 0.16-0.24 s, under the
                 LM3886's mute hold (3.1 s), so into no current whatever the load.

It needs no clean waveform (each leg is a threshold on the instantaneous value, op-amp and transistors far faster than a few hundred
kHz needs). Every transistor is a BC846B (65 V, 0.12 uA of leakage at 70 C), the diodes 1N4148. It sees the return's current only, so a short
from the hot terminal to chassis (bypassing the sense resistor) is not seen by it: that case is covered by the chip's own protection
(the LM3886 cycles on its thermal shutdown; the output coil, the resistor across it, the switch and the wiring stay inside their
ratings indefinitely at 132 V mains; rows in Rickhouse's DESIGN, "A short from the hot terminal to chassis"). A family amp re-checks
that bound with its own chip, coil and wiring.

What a family amp must provide (checked for Rickhouse; another amp re-checks each against its own figures):
  - the block's "rickhouse" delay with RPDL 1M / CPDL 2.2 uF film: pdl is both the turn-on delay and the detector's integrator
    (30-40 uC above the trip); a 22 uF delay capacitor would need ten times the charge and trip ten times slower.
  - closing only into no current: the VOM1271 takes about 30 ms to bring the IRLB4030s' gates up, during which they are in their
    linear region; that is outside their safe operating area into a short at 19-27 V. So the power amp must be muted at every closing:
    the switch closes 0.16-0.24 s after power-on (24-30 V reservoir), and the amp's mute hold must release later than that. The
    opening (the VOM1271's fast turn-off) crosses the linear region in about 1 ms, inside the 1 ms line at up to 43 V / 3.4 A.
  - the latch armed by the un-mute: QSH's hold is 3.3 / 4.1 / 4.4 times pdl's feed when it latches 1 / 2 / 3.1 s after power-on (beta
    80, 0 C, 24 V reservoir). An amp that un-mutes before about 1 s needs CSM / RBLD re-sized; Rickhouse un-mutes at 3.1 s.
  - the power chip's current limit at least a few amps (the legs turn on at 1.1-1.4 A of return current, 70-0 C, through 0.22 ohm 1 %
    and a sense gain of 4): checked at the LM3886's 7 A minimum and 11.5 A typical, tripping 4.4 ms after a short meets the un-muted
    amp, 5.9 ms when it appears while playing hot, the chip taking 0.73-0.89 J (peak 197-214 W) once per power cycle. A different chip
    or limit re-checks the chip's pulse energy and the switch's opening against the MOSFETs' SOA.
  - the + reservoir (24-30 V here) for the latch and the LED; +-15 V for the op-amp; the sense resistor's foot on ground in the speaker's
    return; the release time follows the + reservoir's own decay after the mains stops (5-7 s here).

    fragment(sns, jk, pdl, vp, vcc, vee, opamp, **kw)   the netlist text; nodes sns, jk, pdl, vp (the + reservoir), vcc / vee
                                                      (+-15 V), 0. Models: the block's
                                                      support_models() (Q2N5551, D1N4148) and the amp's own op-amp subcircuit.

THE VALUES AND TIMES ABOVE ARE THE FIRST BUILD'S (2026-12-16). Since 2026-12-23 the parts are design.PROT's: delay 432k / 2.2 uF and 392k, latch RSCB 1M, RSM 470k, RSHB 82k, RBLD 68k, CSM 10 uF; the
switch closes at about 0.9 s (the power-on hold), the latch lets go from 7 s after the mains stops and is still held at 5 s (verify/latch_reset.py, latch_dc.py). The IRLB4030's times and its safe
operating area are void: the part changes to the CSD19536KCS with the family block's gate parts, and all of it is measured again.
"""

SHORT = dict(rsg1=10e3, rsg2=30e3, rsg3=10e3, rsg4=40.2e3, rb=47e3, cb=47e-9, rv1=18e3, rv3=8.2e3, rc=470.0, rscb=4.7e6, rsm=4.7e6,
             csm=2.2e-6, rshb=1e6, rbld=1e6)


def fragment(sns="sk", jk="spj", pdl="pdl", vp="vp", vcc="vp15", vee="vn15", opamp="OPA2134", **kw):
    """the short detector between the sense node sns, the jack's hot terminal jk and the block's delay node pdl. kw overrides SHORT"""
    p = dict(SHORT, **kw)
    return f"""* short detector (amp-blocks/speaker_switch short_detect): return current with the jack near ground empties the turn-on delay and latches it
XSGA {sns} sga1 sga {vcc} {vee} {opamp}
RSG1 sga1 0 {p['rsg1']:g}
RSG2 sga sga1 {p['rsg2']:g}
RSG3 {sns} sgb1 {p['rsg3']:g}
XSGB 0 sgb1 sgb {vcc} {vee} {opamp}
RSG4 sgb sgb1 {p['rsg4']:g}
RSDB1 sga sdb1 {p['rb']:g}
QSD1 sdc sdb1 0 Q2N5551
DSDB1 0 sdb1 D1N4148
CSDB1 sdb1 0 {p['cb']:g}
RSDB2 sgb sdb2 {p['rb']:g}
QSD2 sdc sdb2 0 Q2N5551
DSDB2 0 sdb2 D1N4148
CSDB2 sdb2 0 {p['cb']:g}
RSV1 {jk} sjv {p['rv1']:g}
RSV3 sgb sjv {p['rv3']:g}
QSV3 sdb1 sjv 0 Q2N5551
QSV4 sdb2 0 sjv Q2N5551
RSDC {pdl} sdc {p['rc']:g}
QSH {pdl} sshb 0 Q2N5551
QSC sshb sscb 0 Q2N5551
RSCB {pdl} sscb {p['rscb']:g}
RSHB ssm sshb {p['rshb']:g}
RSM {vp} ssm {p['rsm']:g}
CSM ssm 0 {p['csm']:g}
RBLD ssm 0 {p['rbld']:g}
DSM ssm {vp} D1N4148
"""
