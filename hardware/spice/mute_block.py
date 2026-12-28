"""The mute by rail level (SPDX-License-Identifier: AGPL-3.0-or-later), 2026-12-23. The family's shared block (UH-20's P1), as this amp needs it: it watches the
two reservoirs and, when either falls under its level, mutes the LM3886 before a rail leaves its working range.
- One LM4050-N 2.5 V shunt reference (50 ppm/C maximum, hysteresis 0.7 mV; TI SNOS455H), fed 4.7k from +15 V. SOT-23 pins as the LM4040's.
- One LM393B (two open-collector comparators on +-15 V, wired together on TRIP, 22k to ground). + sense: RT1 from the reservoir, RT2 to ground,
  against the reference; RTH from TRIP is its hysteresis. - sense: RU1 from the reference, RU2 to the reservoir, against ZT (RUZ1 / RUZ2 from TRIP).
- TRIP (0 V idle, about -14.85 V tripped) turns on a BC856B, which empties the pin-8 mute's 10 uF delay capacitor to ground through RQC: pin 8 loses its
  current, and the ordinary un-mute (about 3 s) starts again once both reservoirs are above their upper levels.
Nothing is set (2026-12-25): the four dividers' resistors are 0.1 %, 25 ppm/C, the reference its A grade (0.1 %; 11 mV over temperature). A trimmer set with a meter of 0.5 % was off by up to 0.39 V, fixed parts by 0.23.
"""
SET = 16.84     # V, the falling level of the fixed parts: +16.86 / -16.82 (17.55 until 2026-12-25: a 40 ms loss with the windings at their highest reaches 17.51 V; DESIGN.md, "Room before a mute")
import design as D
V = dict(Rref=4.7e3, vref=2.5, RT1=54.9e3, RT2=10e3, RTH=215e3, RU1=10e3, RU2=67.3e3, RUZ1=287e3, RUZ2=10e3, Rpl=22e3, RQB=4.7e3, RQE=10e3, RQC=D.PROT["rqc"], VOL=-14.85)
def falling(v=V):
    """(+ reservoir's, - reservoir's) falling levels, V"""
    return v["vref"] * (1 + v["RT1"] * (1 / v["RT2"] + 1 / v["RTH"])), v["vref"] * v["RU2"] / v["RU1"]
def rising(v=V):
    p, n = falling(v); return p - v["VOL"] * v["RT1"] / v["RTH"], n - v["VOL"] * v["RUZ2"] / (v["RUZ1"] + v["RUZ2"]) * (1 + v["RU2"] / v["RU1"])
def at(level, v=V):
    """the parts that would put both levels exactly there (a corner or a study)"""
    return dict(v, RT1=(level / v["vref"] - 1) / (1 / v["RT2"] + 1 / v["RTH"]), RU2=level * v["RU1"] / v["vref"])
def corners(v=V, dt=45.0):
    """the lowest and highest falling level (+ reservoir, - reservoir), and what each cause adds (V), every cause at its worst with the same sign: comparator, input offset 4 mV and bias 50 nA
    (LM393B, TI SLCS005, -40 to 85 C), into every input's resistance; reference, 11 mV (A grade, -40 to 85 C, the sheet's own limit), 0.7 mV hysteresis, 120 ppm in the first 1000 h, and its change from the 0.1 mA it is specified at to the 2.4 mA it
    runs at (1.2 mV to 1 mA, then a tenth of the 8 mV allowed to 15 mA) (LM4050AIM3-2.5, TI SNOS455H, 5.6; its B grade prints 24 mV over temperature, more than the C grade's 21); resistors, 0.1 %, 25 ppm/C and 0.1 % of ageing (8000 h; Vishay 28758), the two arms opposite"""
    f = falling(v); kp, kn = f[0] / v["vref"], 1 + v["RU2"] / v["RU1"]; dr = 2 * (1e-3 + 25e-6 * dt + 1e-3); dv = 11e-3 + v["vref"] * 120e-6 + 0.7e-3 + 1.2e-3 + 0.8e-3
    p = dict(comparator=4e-3 * kp + 50e-9 * v["RT1"], reference=dv * kp, resistors=(f[0] - v["vref"]) * dr); n = dict(comparator=4e-3 * kn + 50e-9 * (v["RU2"] + kn / (1 / v["RUZ1"] + 1 / v["RUZ2"])), reference=dv * v["RU2"] / v["RU1"], resistors=f[1] * dr)
    return (f[0] - sum(p.values()), f[1] - sum(n.values())), (f[0] + sum(p.values()), f[1] + sum(n.values())), p, n
MODELS = """* the shared block's parts (UH-20's p1_block.py): sheet-fitted LM4050 and LM393B; the MMBT4403 (RH_PROT=old) on the maker's 2N4403 card
.subckt MBREF k a params: vr=2.5 zr=0.3
Bq k a I=45u*0.5*(1+tanh((V(k,a)-1.5)/0.2))
Br k a I={50u/zr}*(max((V(k,a)-{vr}+45u*{zr})/50u,0)+ln(1+exp(-abs((V(k,a)-{vr}+45u*{zr})/50u))))
Df a k DMBREF
.model DMBREF D(IS=1e-14 N=1)
.ends
.subckt MB393 inp inn vcc vee out params: iol=21m vk=0.57
IB1 vcc inp DC 3.5n
IB2 vcc inn DC 3.5n
Bq vcc vee I=275u*0.5*(1+tanh((V(vcc,vee)-2)/0.05))
Bd d 0 V=0.5*(1+tanh((V(vcc,vee)-2)/0.05))*0.5*(1+tanh((V(inn)-V(inp))/0.2m))
Rd d dl 1k
Cd dl 0 0.3n
Bo out vee I={iol}*V(dl)*tanh(max(V(out,vee),0)/{vk})
.ends
.model MB4403 PNP(Is=650.6E-18 Xti=3 Eg=1.11 Vaf=115.7 Bf=216.2 Ne=1.829 Ise=58.72f Ikf=1.079 Xtb=1.5 Br=3.578 Nc=2 Isc=0 Ikr=0 Rc=.715 Cjc=14.76p Mjc=.5383 Vjc=.75 Fc=.5 Cje=19.82p Mje=.3357 Vje=.75 Tr=111.6n Tf=603.7p Itf=.65 Vtf=5 Xtf=1.7 Rb=10)
"""
def netlist(level=SET, pos="vpr", neg="vnr", vcc="vp15", vee="vn15", cap="mc", v=V):
    # level may be (level, width): the comparators' input width in V instead of the card's 0.2 mV (2026-12-25, a solver aid for the loud mains-loss row, which stops at the trip with the
    # card's own; 2 mV is half the offset counted in corners() and moves the trip by at most 10 mV or so)
    level, wd = level if isinstance(level, tuple) else (level, None); v = v if level == SET else at(level, v); f, r = falling(v), rising(v)
    return (f"* the mute by rail level: falls at {f[0]:.2f} / -{f[1]:.2f} V, lets go at {r[0]:.2f} / -{r[1]:.2f} V\n" + (MODELS if wd is None else MODELS.replace("/0.2m))", f"/{wd:g}))")) +
            f"RMBR {vcc} mbr {v['Rref']:g}\nXMBR mbr 0 MBREF vr={v['vref']:g}\n"
            f"RMBT1 {pos} mbp {v['RT1']:.6g}\nRMBT2 mbp 0 {v['RT2']:g}\nRMBTH mbt mbp {v['RTH']:g}\nCMBP mbp 0 1n\n"
            f"RMBU1 mbr mbn {v['RU1']:g}\nRMBU2 mbn {neg} {v['RU2']:.6g}\nCMBN mbn 0 1n\nRMBZ1 mbt mbz {v['RUZ1']:g}\nRMBZ2 mbz 0 {v['RUZ2']:g}\n"
            f"XMBP mbp mbr {vcc} {vee} mbt MB393\nXMBN mbz mbn {vcc} {vee} mbt MB393\nRMBPL mbt 0 {v['Rpl']:g}\nCMBPL mbt 0 1n\n"
            f"RMBQB mbt mbb {v['RQB']:g}\nRMBQE mbb 0 {v['RQE']:g}\nQMB mbq mbb 0 {'BC856B' if D.PROT['pnp'] == 'BC856B' else 'MB4403'}\nRMBQC mbq {cap} {v['RQC']:g}\n")
if __name__ == "__main__":
    lo, hi, p, n = corners(); print("falls at +%.2f / -%.2f V, " % falling() + "lets go at +%.2f / -%.2f V" % rising() + f"; corners + {lo[0]:.2f} to {hi[0]:.2f} V, - {lo[1]:.2f} to {hi[1]:.2f} V; mV: + " + ", ".join(f"{k} {1e3 * x:.0f}" for k, x in p.items()) + "; - " + ", ".join(f"{k} {1e3 * x:.0f}" for k, x in n.items()))
