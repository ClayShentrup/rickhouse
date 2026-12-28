"""The DC at the speaker with every offset at its sheet's maximum, and the trimmer that takes it out (SPDX-License-Identifier: AGPL-3.0-or-later), 2026-12-23, the trimmer 2026-12-24.
Operating points of the registered offset corner (netlist.offsets), both signs:
  untrimmed   the DC at the speaker, at most a tenth of the DC detector's threshold
  range       the trimmer (design.OFFSET_NULL) at either end has to take the worst offset past zero, by a quarter of it at least
  set         at the wiper that nulls the worst case: what a change of one regulated rail by 2 % and a move of the wiper by 0.5 % leave, against LEFT
LEFT: a power event may put a band-passed peak at the speaker of at most 20 dB over the amp's own idle hiss (DESIGN.md, "Offsets"): 8.9 mV with -61.0 dBV(A); an opening of the switch turns
standing DC into a click of about that DC over the speaker's electrical Q: 2.86 times with an EVM12L (Qes 0.245; UH-20, 2026-12-24: 5 mV gives 14.3), so 3.1 mV may stand; half of it for the trimmer's own share, the rest for drift.
  drift       the LM3886's sheet gives no figure for it, so each amp is read at build: nulled to SET at a case of 30 C, then the DC cold (a case of 25 C) and with the heatsink at 55 C after loud playing may differ by at most READ, or the
              chip is changed. What such an amp can still have standing from 0 to 90 C at the case: the chip's own offset goes with absolute temperature (a bipolar pair, 10 mV at most), its offset current (0.2 uA at most) with the
              bias current (SNAS091C, figure 13) through RPF, the OPA2140 at most 1 uV a degree (SBOS498F) over two thirds of the case's change; each reading 0.05 mV off. The worst mix of the three that passes the reading, against STAND
    offset_dc.py"""
import itertools, os, re, sys, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from spice import run, N, D
TH = 1.09   # the detector's lower threshold, V (dc_detect.py)
HISS = -61.0; BAR = 10 ** ((HISS + 20) / 20); STAND = BAR / 2.86; LEFT = STAND / 2
SET, READ, ERR = 0.5e-3, 0.6e-3, 0.05e-3
def drift(screen=True):
    ib = lambda T: np.interp(T, [0, 25, 50, 75, 100], [.145, .122, .105, .093, .086]) / .122; f = lambda T: np.array([10e-3 * (T - 30) / 298, .2e-6 * D.PA["Rf"] * (ib(T) - ib(30)), 1e-6 * (T - 30) * 2 / 3]); w = 0
    for T in (0, 90):
        for x in itertools.product(np.linspace(-1, 1, 81), np.linspace(-1, 1, 81), (-1, 0, 1)):
            if not screen or abs(np.dot(x, f(55) - f(25))) <= READ + 2 * ERR: w = max(w, abs(np.dot(x, f(T))))
    return w + SET + ERR
bad = 0
def dc(sg, w=None, edit=()):
    keep = D.OFFSET_NULL
    if w is not None: D.OFFSET_NULL = dict(keep, w=w)
    try: t = N.build({}, supply="dc", offset=sg)
    finally: D.OFFSET_NULL = keep
    for a, b in edit: assert t.count(a) == 1, a; t = t.replace(a, b)
    o = run(t + ".control\nop\nprint v(po) v(sk)\n.endc\n.end\n", "ofs")[1]; v = {k: float(x) for k, x in re.findall(r"v\((\w+)\) = (\S+)", o)}; return v["po"] - v["sk"]
Y = {}
for sg in (None, 1, -1):
    y = Y[sg] = dc(sg); ok = abs(y) < TH / 10; bad += not ok
    print(f"  offsets {'none' if sg is None else '+max' if sg > 0 else '-max'}: speaker {1e3 * y:+.2f} mV ({1e6 * y * y / 6.4:.0f} uW; {100 * abs(y) / TH:.1f} % of the detector's threshold)" + ("" if ok else "  FAIL"), flush=True)
print(f"  bar for a power event {1e3 * BAR:.1f} mV, so at most {1e3 * STAND:.1f} mV standing: untrimmed it is {'over' if max(map(abs, Y.values())) > STAND else 'inside'}")
if D.OFFSET_NULL:
    for sg in (1, -1):
        a, b = dc(sg, 0.0), dc(sg, 1.0); far = min((a, b), key=lambda q: q * (1 if Y[sg] > 0 else -1)); room = -far / Y[sg]; ok = room >= 0.25; bad += not ok; w = a / (a - b)
        r = [dc(sg, w), dc(sg, w, [("VP15 vp15 0 15.0", "VP15 vp15 0 15.3")]), dc(sg, w + 0.005), dc(sg, w - 0.005)]; m = max(map(abs, r)); ok2 = m <= LEFT; bad += not ok2
        print(f"  offsets {'+' if sg > 0 else '-'}max: trimmer's ends {1e3 * a:+.1f} / {1e3 * b:+.1f} mV, past zero by {room:.2f} of the offset{'' if ok else '  FAIL'}; set at {w:.3f}: {1e3 * r[0]:+.3f} mV, +15 V up 2 % {1e3 * r[1]:+.3f}, wiper +-0.5 % {1e3 * r[2]:+.3f} / {1e3 * r[3]:+.3f} (at most {1e3 * LEFT:.1f}){'' if ok2 else '  FAIL'}", flush=True)
def quad(sag, sg):   # the four amplifiers of Sag's package, the fourth Q2's bias follower, at 0.22 mV each, signs sg (OPA4140, SBOS498, over temperature); what it does at the speaker, and to the driver pair's tail
    t = N.build(dict(sag=sag), supply="dc"); v = 0.22e-3
    for k, g in zip("ABCD", sg): a = "XQ2C q2bb " if k == "D" else f"XDP{k} 0 "; assert t.count(a) == 1; t = t.replace(a, f"VOF{k} of{k} {a.split()[1]} {g * v:g}\n{a.split()[0]} of{k} ")
    o = run(t + ".control\nop\nprint v(po) v(sk) v(dpe) v(s4) v(t4m)\n.endc\n.end\n", "ofs")[1]; q = {k: float(x) for k, x in re.findall(r"v\((\w+)\) = (\S+)", o)}
    return q["po"] - q["sk"], (q["dpe"] - q["s4"]) / D.SAG["Rk"] / ((q["s4"] - q["t4m"]) / D.TAIL["drv"][0])
for sag in (0, 10):
    y0, i0 = quad(sag, (0, 0, 0, 0)); Z = [quad(sag, q + (1,)) for q in itertools.product((1, -1), repeat=3)]; y1 = max((z[0] for z in Z), key=lambda y: abs(y - y0)); i1 = max((z[1] for z in Z), key=lambda y: abs(y - i0)); ok = abs(y1 - y0) < 0.05e-3 and abs(i1 - i0) < 0.02; bad += not ok
    print(f"  Sag {sag}, its quad's offsets at the sheet's largest, all adding up: {1e3 * (y1 - y0):+.4f} mV at the speaker (two capacitors stand between), {100 * (i1 - i0):+.2f} % of the driver pair's tail current{'' if ok else '  FAIL'}", flush=True)
a, b = drift(False), drift(); ok = b <= STAND; bad += not ok; print(f"  drift, 0 to 90 C at the case: any chip in the sheet {1e3 * a:.1f} mV standing at most; one that passes the reading at build ({1e3 * READ:.1f} mV between cold and 55 C) {1e3 * b:.1f} mV (at most {1e3 * STAND:.1f}), so the switch's opening may raise it {BAR / b:.1f} times" + ("" if ok else "  FAIL"))
print("offset_dc:", "FAIL" if bad else "PASS"); sys.exit(1 if bad else 0)
