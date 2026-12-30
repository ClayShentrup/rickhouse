"""The whole amp with the supply it has in a power event (SPDX-License-Identifier: AGPL-3.0-or-later), 2026-12-23: a registered
builder, moved here from verify/power_cycle.py so that no verify script edits the circuit.

build(knobs, envelope=..., ...) = netlist.build(supply="xfmr", rails="real") with
  - the mains behind an envelope (a stimulus: a PWL of 0..1 on the secondary's open-circuit voltage);
  - each fixed source following what feeds it: the +-15 V regulators (reservoir less 2 V, floored at 0), the +22 V LDO (the
    doubler's tap less 0.35 V), and the regulators' input currents scaled with their outputs;
  - the LM3886 with its undervoltage protection and its mute pin, through the design's mute hold (design.PA_MUTE);
  - switch=True: the speaker switch and its protection (design.DC_PROTECT) between the LM3886 and the speaker.
Corners are arguments and are written into the deck as "* corner" lines (the stamp prints them): mains (a factor on the secondary's
voltage), cres (a factor on the reservoirs C_RES, C_LOC and the doubler's), pa_card (an LM3886 card of models.lib), beta (the mute
hold's BC856B, the card's BF). load: a resistor in place of the speaker (the test fixture, a "* stimulus" line). smooth: the switch block's smooth
W1 / S1 forms (a solver aid). fault: an output device shorted to a rail (the test fixture). mute_ic: the mute hold's two capacitors' starting voltage (an amp that has been on for a while)."""
import math, os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import design as D, netlist as N, ngrun, mute_block as MB

def _values(mains, cres, pa_card, smooth, main=1.0, rw=None):
    """the named corner's values into design.py while the deck is built; returns what puts the design's own back"""
    keep = (D.XFMR, D.C_RES, D.C_LOC, D.JTAP, D.PA_CARD, os.environ.get("RH_SWSMOOTH"))
    D.XFMR = dict(D.XFMR, vac=D.XFMR["vac"] * mains, rw=rw or D.XFMR["rw"]); D.C_RES *= cres * main; D.C_LOC *= cres
    D.JTAP = dict(D.JTAP, C=D.JTAP["C"] * cres, Cp=D.JTAP["Cp"] * cres); D.PA_CARD = pa_card or D.PA_CARD
    if smooth: os.environ["RH_SWSMOOTH"] = "1"
    return keep
def _restore(keep):
    D.XFMR, D.C_RES, D.C_LOC, D.JTAP, D.PA_CARD = keep[:5]
    if keep[5] is None: os.environ.pop("RH_SWSMOOTH", None)
    else: os.environ["RH_SWSMOOTH"] = keep[5]

def _load(txt, ohm):
    drop = ("RSRE ", "LSL1 ", "LSL2 ", "RSL2 ", "RSES ", "LSES ", "CSES "); out = []; n = 0
    for l in txt.split("\n"):
        if l.startswith("RSRE "): out.append(f"RSRE {l.split()[1]} sk {ohm:g}")
        if l.startswith(drop): n += 1; continue
        out.append(l)
    assert n == 7, n
    return "\n".join(out)

def build(knobs=None, envelope="0 1", mains=1.0, cres=1.0, pa_card=None, beta=None, switch=True, load=None, smooth=False, mute=True, mute_ic=None, fault=None, main=1.0, trip=MB.SET, mute_settle=None, offset=None, rw=None, vreg=2.0, **kw):
    # offset (2026-12-23): +1 / -1, the offset corner with the chip's own offset ahead of its mute (it appears at the un-mute); +2 / -2, behind it (there from the start: the switch closes on it)
    kw.setdefault("supply", "xfmr"); kw.setdefault("rails", "real"); kw.setdefault("title", "Rickhouse power")
    keep = _values(mains, cres, pa_card, smooth, main, rw)   # main: the two reservoirs ahead of Sag as another part (1.5 = 15 mF), times the corner
    try:
        txt = _supply(N.build(knobs, **kw), envelope, beta, mute, vreg, kw.get("iq"))
        if offset:
            sg = 1 if offset > 0 else -1; txt = N.offsets(txt, sg, chip=abs(offset) == 1); a = "BMU pinm 0 V = v(pinp) * v(mf)"; assert txt.count(a) == 1
            if abs(offset) == 2: txt = txt.replace(a, a + f" + {sg * D.OFFSET['pa']:g}") + "* corner offset=behind the mute\n"
        if trip and mute: txt = txt.rstrip("\n") + "\n" + MB.netlist(trip)   # the mute by rail level; trip=None: without it
        if switch:
            b = "VISPK po spa 0"; assert txt.count(b) == 1
            txt = txt.replace(b, "VISPK pox spa 0\n" + D.part_netlist(D.DC_PROTECT, "po", "pox", mains_sense=True)).replace("* corner speakerswitch=none\n", "")
        card = D.PA_CARD
    finally: _restore(keep)
    if load: txt = _load(txt, load)
    if fault:   # the fixture for a failed output device: the output shorted to a rail through 0.05 ohm, phased in over 1 ms from t, and
        # the LM3886's own stage taken out through its undervoltage input. fault = (+1 or -1, t)
        rail = "vps" if fault[0] > 0 else "vns"; t = fault[1]; a = "BUV uvp 0 V = "; assert txt.count(a) == 1
        txt = txt.replace(a, a + "(1 - v(flt)) * ").rstrip("\n") + f"\nBFLT po {rail} I = (v(po) - v({rail})) * v(flt) * 20\nVFLT flt 0 PWL(0 0 {t:.17g} 0 {t + 1e-3:.17g} 1)\n"
    cor = ([f"mains=x{mains:g}"] if mains != 1 else []) + ([f"reservoirs=x{cres:g}"] if cres != 1 else []) + ([f"mainreservoirs=x{main:g}"] if main != 1 else []) + ([f"lm3886={card}"] if card != "LM3886" else []) \
        + ([f"betaQM8U={beta:g}"] if beta else []) + ([f"winding={rw:g}ohm"] if rw else []) + ([f"regulatordropout={vreg:g}V"] if vreg != 2.0 else []) + (["opampcurrent=max"] if kw.get("iq") else []) + ([] if mute else ["mute=none"]) + ([] if trip == MB.SET else [f"trip={trip or 'none'}"]) + (["switchmodel=smooth"] if smooth else [])
    stim = ["mains=envelope"] + ([f"load={load:g}ohm"] if load else []) + ([f"mutecaps={mute_ic:g}V"] if mute_ic else []) + ([f"mutesettled={mute_settle[0]:g}V until {mute_settle[1]:g}s"] if mute_settle else []) + ([f"fault={'vps' if fault[0] > 0 else 'vns'}"] if fault else [])
    txt = txt.rstrip("\n") + "\n" + "".join(f"* corner {c}\n" for c in cor) + "".join(f"* stimulus {c}\n" for c in stim)
    if mute_settle:   # a fixture: the rail-level mute empties the delay capacitor at power-on, and it takes about 30 s to settle; this holds it at its settled level until t
        txt += f"BMFX mc 0 I = (v(mc) - ({mute_settle[0]:g}))/1k * 0.5*(1 - tanh((time - {mute_settle[1]:.17g})/1m))\n"
    if mute_ic: txt += f".ic v(mc)={mute_ic:g} v(mn)={mute_ic:g}\n"
    return N.Deck(ngrun.register("power.build", txt))

# (2026-12-23) every transistor of the protection: which must stay off in which state of protection(), and the current it carries when it is on
BJT_DECL = """* bjt QM8U linear imin=0.5m
* bjt QMB offstate states=play ion=20m
* bjt QPD1 offstate states=play ion=@FEED@
* bjt QPD2 offstate states=play ion=@FEED@
* bjt QHD offstate states=play ion=@FEED@
* bjt QACB active
* bjt QACA offstate states=play ion=@FEED@
* bjt QPDR offstate states=start,latched ion=0.1m
* bjt QPDS offstate states=start,latched ion=17m
* bjt QSD1 offstate states=play,start ion=10m
* bjt QSD2 offstate states=play,start ion=10m
* bjt QSV3 active
* bjt QSV4 active
* bjt QSH offstate states=play ion=@PDL@
* bjt QSC offstate states=latched ion=@CLAMP@
"""
def protection(state="play", mains=1.0, trip=MB.SET, seed=False):
    """the protection alone at DC, for its leakage and rest checks (verify/offstate_rh.py): the mute hold, the mute by rail level, the speaker switch with its two
    detectors, on sources at their levels at rest. state: "play" (on for long), "start" (just switched on: the delay capacitors still empty), "latched" (a short was seen).
    The latch has two states at rest, and an operating point can fall into either: the delay node is held at its level by a source, or (seed) QSH's base starts shorted, for the caller to release"""
    vpk = D.XFMR["vac"] * mains * math.sqrt(2); vr = vpk - 1.5; mn = -(vpk - 0.7) * 0.92
    t = [f"* Rickhouse protection {state}", f".include {N.MODELS}", f"VPR vpr 0 {vr:.5g}\nVNR vnr 0 {-vr:.5g}\nVP15 vp15 0 15\nVN15 vn15 0 -15\nVMN mn 0 {mn:.5g}\nVACN acn 0 {-mn:.5g}\nVXA xa 0 0\nVXB xb 0 0\nVGP gp 0 0\nVPO po 0 0\nVSK sk 0 0\nRSPJ spj 0 8\nRPOX pox spj 0.04",
         "BM8V m8x 0 V = -2.6\nVM8 m8x m8y DC 0", D.part_netlist(D.PA_MUTE, "m8y").rstrip(), D.part_netlist(D.DC_PROTECT, "po", "pox", mains_sense=True).rstrip(), MB.netlist(trip).rstrip()]
    if state == "start": t.append("VFX1 pdl 0 0\nVFX2 mc 0 0\nVFX3 ssm 0 0")
    if state == "latched": t.append("VFX1 pdl 0 0.02")   # (QSH's own saturated level, held: with QSC off it holds it, verify/latch_dc.py)
    import re
    f = lambda n: float(re.search(rf"^{n} \S+ \S+ (\S+)", "\n".join(t), re.M)[1]); rl, rb, rs = f("RPDL"), f("RPDB"), f("RSCB"); von = 1.3; pdl = (vr / rl + von / rb + 0.65 / rs) / (1 / rl + 1 / rb + 1 / rs); feed = (pdl - von) / rb
    if state == "play": t.append("RFX1 sshb 0 1m" if seed else f"VFX1 pdl 0 {pdl:.5g}")
    return N.Deck(ngrun.register("power.protection", "\n".join(t) + "\n" + BJT_DECL.replace("@FEED@", f"{feed:.4g}").replace("@PDL@", f"{vr / f('RPDL'):.4g}").replace("@CLAMP@", f"{vr / f('RSM') / (1 / f('RSM') + 1 / f('RBLD') + 1 / f('RSHB')) / f('RSHB'):.4g}")))

# (2026-12-10) smooth limits: hard min / max and clamped ramps in these sources put derivative kinks into the Newton solve, and
# ngspice's timestep collapsed at them (the un-mute's clamp, 2.96 s)
# (2026-12-10, fixed: found by Hanwell's power agent) ngspice clamps exp() (about exp(228)), so the plain softplus k*ln(1+exp(x/k))
# topped out at 228 k = 4.56 V and smin(15, spos(...)) sat at 10.44 V whatever the input: the regulators' outputs were a constant
# 10.44 V from t = 0 (before 2026-12-10 every power_cycle / dc_protect result is void). The numerically safe form below keeps the
# exp argument <= 0; checked against the analytic value over -40..60 V in ngspice.
def spos(x, k=0.02): return f"(max(({x}),0) + {k}*ln(1+exp(-abs({x})/{k})))"
def smin(a, x, k=0.02): return f"({a} - " + spos(f"{a} - ({x})", k) + ")"

def _supply(txt, envelope, beta=None, mute_on=True, vreg=2.0, iq=None):
    """the ideal sources of netlist.build(supply="xfmr", rails="real") replaced by what they stand for in a power event"""
    vpk = D.XFMR["vac"] * np.sqrt(2); f = D.XFMR["f"]; rd = N.reg_draw(iq); rr, cc = D.VJ_RC; vset = D.VJ + rr * rd["j"]
    pm = getattr(D, "PA_MUTE", None) if mute_on else None
    rep = {f"VTA xa0 gp SIN(0 {vpk:.6g} {f} 0 0 90)": f"VMENV menv 0 PWL({envelope})\nBTA xa0 gp V = v(menv)*{vpk:.9g}*cos(2*pi*{f:g}*time)",
           f"VTB xb0 gp SIN(0 {vpk:.6g} {f} 0 0 270)": f"BTB xb0 gp V = -v(menv)*{vpk:.9g}*cos(2*pi*{f:g}*time)",
           f"VP15 vp15 0 {D.VOP}": f"BP15 vp15 0 V = " + smin(f"{D.VOP:g}", spos(f"v(vpr,gp) - {vreg:g}")),
           f"VN15 vn15 0 {-D.VOP}": f"BN15 vn15 0 V = -(" + smin(f"{D.VOP:g}", spos(f"v(gp,vnr) - {vreg:g}")) + ")",
           f"IREGJ vjr gp {rd['j']:g}": f"BREGJ vjr gp I = {rd['j']:g}*max(v(vjf),0)/{D.VJ:g}",
           f"IREGP vpr gp {rd['p']:g}": f"BREGP vpr gp I = {rd['p']:g}*max(v(vp15),0)/{D.VOP:g}",
           f"IREGN gp vnr {rd['n']:g}": f"BREGN gp vnr I = {rd['n']:g}*max(-v(vn15),0)/{D.VOP:g}",
           f"VLDS ldo0 gp DC {vset:.6g}": f"BLDS ldo0 gp V = " + smin(f"{vset:.9g}", spos("v(vjr,gp) - 0.35"))}
    for a, b in rep.items():
        assert txt.count(a) == 1, a; txt = txt.replace(a, b)
    a = f"XPA pinp pn po vps vns {D.PA_CARD}"; assert txt.count(a) == 1
    uvp = "0.5*(1+tanh((-v(vns) - 9.25) / 0.1)) * 0.5*(1+tanh((v(vps) - v(vns) - 12.5) / 0.2))"
    if pm is None:      # no mute network in the design: pin 8 straight to V- through 22k (the minimum the part needs to play)
        mute = "VM8 m8 vns DC 0\nRM8 m8x m8 22k\nBM8V m8x 0 V = -2.6"
    else:               # the design's mute network, built from design.PA_MUTE's own netlist text, pin 8 at -2.6 V into node m8x
        mute = "BM8V m8x 0 V = -2.6\nVM8 m8x m8y DC 0\n" + D.part_netlist(pm, "m8y")
    b = (mute + f"\nBUV uvp 0 V = {uvp}\nBMF mf 0 V = v(uvp) * 0.5*(1+tanh((i(VM8) - 0.35m) / 0.075m))\n"
         "BMU pinm 0 V = v(pinp) * v(mf)\nXPA pinm pn po vps vns uvp LM3886P")
    txt = txt.replace(a, b) + lm3886p()
    if beta: txt = txt.replace(f" mc me {D.PROT['pnp']}", " mc me QM8B") + D.PROT_MODELS.split("\n")[1].replace("BC856B", "QM8B").replace("Bf=350", f"Bf={beta:g}") + "\n"   # (the sheet's 220 minimum at 2 mA: 260)
    return txt

# the LM3886 macromodel (spice/models.lib: OPAMP with the LM3886's parameters) with its under-voltage protection: while it holds
# (u = 0) the part's internal biasing is off, so its output stage is open (the speaker returns the output to ground) and its
# internal state is reset; as it releases, the output stage connects from that reset state (the data sheet: no DC output spikes)
LM3886P = """.subckt LM3886P inp inn out vcc vee u
Ren inp in1 17.5k
B1 0 x I=0.019*tanh(0.050265*(V(in1)-V(inn))/0.019)
C1 x 0 1n
R1 x 0 1.11408e7
Bres x 0 I=(1-V(u))*V(x)*1e-2
Bxh xh 0 V=0.5*(V(vcc)+V(vee)) + 1 + 0.5*(max(V(vcc)-V(vee),0) + 0.02*ln(1+exp(-abs(V(vcc)-V(vee))/0.02)))
Bxl xl 0 V=0.5*(V(vcc)+V(vee)) - 1 - 0.5*(max(V(vcc)-V(vee),0) + 0.02*ln(1+exp(-abs(V(vcc)-V(vee))/0.02)))
Dxh x xh DCLAMP
Dxl xl x DCLAMP
G2 0 y x 0 1
R2 y 0 1
C2 y 0 1.59155e-7
* (2026-12-15) the limits held on their own side of mid-supply (they crossed below 4.1 V of span: a negative-slope region that stalled
* ngspice at switch-on; models_check.py asserts the output is monotone in the input at every span)
Bt t 0 V=0.5*(V(vcc)+V(vee)) + max(V(vcc)-1.6-0.5*(V(vcc)+V(vee)),0) + 0.02*ln(1+exp(-abs(V(vcc)-1.6-0.5*(V(vcc)+V(vee)))/0.02))
Bb b 0 V=0.5*(V(vcc)+V(vee)) - max(0.5*(V(vcc)+V(vee))-V(vee)-2.5,0) - 0.02*ln(1+exp(-abs(0.5*(V(vcc)+V(vee))-V(vee)-2.5)/0.02))
Bo o1 0 V=V(y) - 0.15*ln(1+exp((V(y)-V(t))/0.15)) + 0.15*ln(1+exp((V(b)-V(y))/0.15))
* (2026-12-17, the family macro's fixes) output current funded by the rails (the same current the output delivers taken from
* the + pin when sourcing, given to the - pin when sinking; o1 stays within the rails' limits); the quiescent current flows vcc -> vee as the card's
* Figure 6 table q(span) times its iq (the mute region's current included, so not gated by u); clamps centered on mid-supply
Bro o1 o2 I=V(o1,o2)/0.25
Vis o2 o3 0
Bsw o3 out I=(V(o3)-V(out))*(1e-9+V(u)*1e3)
DOP out vcc ESDI
DON vee out ESDI
@Q@
Biq vcc vee I=V(q)*@IQ@
Bsp vcc 0 I=0.5*(i(Vis)+abs(i(Vis)))
Bsn 0 vee I=0.5*(abs(i(Vis))-i(Vis))
.ends
"""
# (2026-12-17) its quiescent current is the models.lib card's (design.PA_CARD: 50 mA typ, or the 85 mA corner), read by
# netlist.pa_iq(); it was 25 mA typed in here, half the sheet's. While u holds (|V+| + |V-| under 12.5 V) it draws nothing.
def lm3886p(card=None): return LM3886P.replace("@IQ@", f"{N.pa_iq(card):g}").replace("@Q@", N.pa_qline(card))
