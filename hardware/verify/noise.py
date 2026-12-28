"""Noise floor at the speaker (SPDX-License-Identifier: AGPL-3.0-or-later): ngspice .noise, output v(po, sk) (the speaker
terminals) with the guitar connected and silent (its pickup, pots and cable are in the netlist, so their noise is counted),
integrated 20 Hz - 20 kHz flat and A-weighted (IEC 61672 A curve).
(2026-12-23) Counted now, after the hiss audit: the three regulators' sheet noise, as parts in the netlist (rails="noisy": design.REG_NOISE; the +22 V rail's
100 ohm / 1000 uF); every op-amp's 1/f rise; every op-amp's supply rejection. The last two act at the same place as the macro's own flat noise (its Ren,
at the + input), so each is that part's share of the output times the ratio of densities, from ngspice's own per-device listing:
  1/f   OPA1655 (SBOS901C): 11.8 / 4.3 / 2.9 nV at 100 Hz / 1 k / 10 k. OPA1642 (SBOS484D): 8 / 5.8 / 5.1 nV at 10 / 100 Hz / 1 k. OPA2134 (SBOS058B): 8 nV at 1 kHz
        and 1.2 uVrms over 20 Hz - 20 kHz, which sets its 1/f. The LM3886 (SNAS091C) gives only 2.0 uV A-weighted, typical (10 uV maximum: "noisy chip").
  PSRR  1 mV/V at 10 kHz falling 20 dB per decade below it, both regulated rails: worse than the sheets' curves.
  tank  what is on the send (the preamp's noise and the driver's own) through the springs, added as uncorrelated (they delay it): the noise current in the input coil
        times the tank's sensitivity (design.TANK: 6.5 mV at the nominal drive, an assumption until a tank is measured), flat, then the return's own path to the speaker.
  J201  the card's flicker term (KF 60.5e-18, AF 0.5) puts 34 nV at the gate at 1 kHz and 106 nV at 100 Hz at 100 uA, where the sheet's curve (Vishay Siliconix J/SST201,
        70233 Rev. G, 15-Mar-04, page 5, "Equivalent Input Noise Voltage vs. Frequency", 100 uA, VDS 10 V) reads 8 and 12, and its table 6 typical at VGS = 0. So each
        J201's flicker share is taken out and the sheet's excess over its 100 kHz floor put at the same gate, through the same path (the card's own transfer, from its
        gm and drain current at the operating point). Typical: the sheet gives no maximum. The card's channel noise stays. In the "tank" term it is the card's still (over).
What in this netlist is not a part, and where its noise is (2026-12-24): the op-amps and the LM3886 are macros, whose only noise is one resistor for the voltage noise, corrected as above;
their current noise is left out (OPA1655 6 fA, OPA2134 3 fA per root Hz: 3 nV in 500k of pickup at resonance, beside about 90 nV of the resistance itself). The three regulated rails are ideal
sources with the sheets' noise in series. VPR and VNR, the chip's reservoirs, are ideal and silent: their ripple is hum, supply_hum.py. The tank is a coil and a sensitivity (above). Everything
else in the signal path is a resistor, a capacitor, a coil, a diode, an LED or a J201 with its own noise; there is no behavioral source in it.
The LM337's sheet names no ADJ capacitor for its noise row; its figure is used as given.
    noise.py [--humbucker] [KNOBS JSON ...]     prints the floor and what makes it"""
import sys, json, re, numpy as np
from spice import run, wr, N, D
EN = dict(OPA1655=lambda f: (7.1 + 13100 / f) / 18.5, OPA1642=lambda f: 1 + 400 / f / 26, OPA4140=lambda f: 1 + 29 / f, OPA2140=lambda f: 1 + 29 / f, OPA2134=lambda f: 1 + 23600 / f / 64, LM3886=lambda f: 1 + 0 * f)   # (en / the macro's flat en) squared
FLAT = dict(OPA1655=4.3e-9, OPA1642=5.1e-9, OPA4140=5.1e-9, OPA2140=5.1e-9, OPA2134=8e-9)
JF = np.array([10, 30, 100, 300, 1e3, 3e3, 1e4, 3e4, 1e5]); JE = np.array([17.3, 14.6, 12.0, 9.9, 8.0, 6.3, 5.1, 4.4, 4.25]) * 1e-9; KF, AF = 60.54e-18, .5   # the sheet's curve; the card's own two
def j_excess(f): return np.maximum(np.interp(np.log(f), np.log(JF), JE) ** 2 - JE[-1] ** 2, 0)   # V^2 / Hz at the gate, over the floor
def aweight_db(f):
    f2 = f * f
    ra = 12194 ** 2 * f2 ** 2 / ((f2 + 20.6 ** 2) * np.sqrt((f2 + 107.7 ** 2) * (f2 + 737.9 ** 2)) * (f2 + 12194 ** 2))
    return 20 * np.log10(ra) + 2.0
PICKUP = "own"   # or "humbucker": the family's fixture, 8.2k, 4.4 H, 470 pF with the cable (kept_common.humbucker)
def build(*a, **k):
    t = N.build(*a, **k)
    if PICKUP == "own": return t
    import kept_common as KC; return KC.humbucker(t)
def parts(kn, out="po", ref="sk", rails="noisy", jfets=None, temp=None, noisy_chip=1.0):
    """f, the total density, and each source's share of the output density (V / root Hz)"""
    txt = build(kn, supply="dc", rails=rails, jfets=jfets, temp=temp); ops = {("x" + a).lower(): p for a, p in re.findall(r"^X(\w+) .*?\b(OPA\w+|LM3886)\w*\s*$", txt, re.M)}
    ren = [f"onoise_r.{x}.x1.ren" for x in ops]; rz = ["onoise_rnzp", "onoise_rnzn", "onoise_rnzj"] if rails == "noisy" else []; js = [N.jfet(q) for q in re.findall(r"^X?J(Q\w+) .*\bJ201", txt, re.M)]; fl = [f"onoise_{j}_1overf" for j in js]; col = ["onoise_spectrum"] + ren + rz + fl; assert js
    d, o = run(txt + f".noise v({out},{ref}) VEMF dec 40 20 20k 1\n.control\nrun\nsetplot noise1\nwrdata @D@/n.txt {' '.join(col)}\nop\nprint {' '.join(f'@{j}[gm] @{j}[id]' for j in js)}\n.endc\n.end\n", "noise"); f, y = wr(d + "/n.txt", len(col))
    s = dict(zip(col, y)); q = {"rest": s["onoise_spectrum"] ** 2 - sum(s[c] ** 2 for c in ren + rz + fl)}
    for x, p in ops.items():
        v = s[f"onoise_r.{x}.x1.ren"] ** 2; p = "LM3886" if p.startswith("LM3886") else p; q[x] = v * EN[p](f) * (noisy_chip ** 2 if p == "LM3886" else 1)
        if p in FLAT and rails == "noisy": q[x] = q[x] + v * ((1e-3 * f / 1e4) ** 2 * (D.REG_NOISE["P"] ** 2 + D.REG_NOISE["N"] ** 2)) / FLAT[p] ** 2
    for j in js:
        gm, i = (abs(float(re.search(rf"@{re.escape(j)}\[{k}\]\s*=\s*(\S+)", o).group(1))) for k in ("gm", "id")); q[j + " 1/f"] = s[f"onoise_{j}_1overf"] ** 2 / (KF * i ** AF / f / gm ** 2) * j_excess(f)
    for c in rz: q[{"p": "+15 V", "n": "-15 V", "j": "+22 V"}[c[-1]] + " rail"] = s[c] ** 2
    tk = D.TANK; b = build(kn, supply="dc", rails=rails, jfets=jfets, temp=temp)
    d, o = run(b + ".noise v(rc3) VEMF dec 40 20 20k\n.control\nrun\nsetplot noise1\nwrdata @D@/n.txt onoise_spectrum\n.endc\n.end\n", "noise"); _, (vn,) = wr(d + "/n.txt", 1)
    c = b.replace("VEMF emf 0 DC 0 AC 1", "VEMF emf 0 DC 0"); assert c.count("VTK tke 0 DC 0") == 1; c = c.replace("VTK tke 0 DC 0", "VTK tke 0 DC 0 AC 1")
    d, o = run(c + f".ac dec 40 20 20k\n.control\nrun\nwrdata @D@/h.txt vm({out},{ref})\n.endc\n.end\n", "noise"); _, (h,) = wr(d + "/h.txt", 1)
    q["tank"] = (vn / tk["Rin"] * tk["v_rated"] / tk["i_rated"] * h) ** 2
    return f, q
def total(f, q):
    w = 10 ** (aweight_db(f) / 10); p = sum(q.values()); return np.sqrt(np.trapezoid(p, f)), np.sqrt(np.trapezoid(p * w, f))
def noise(kn, out="po", ref="sk", **k):
    f, q = parts(kn, out, ref, **k); flat, aw = total(f, q); return f, np.sqrt(sum(q.values())), flat, aw
if __name__ == "__main__":
    if "--humbucker" in sys.argv: sys.argv.remove("--humbucker"); PICKUP = "humbucker"
    sets = [json.loads(a) for a in sys.argv[1:]] or [{}, {"gain": 3}, {"shade": 10}, {"master": 0}, {"master": 1}, {"gain": 10, "master": 10, "treble": 10, "bass": 10, "shade": 0}, {"gain": 5, "master": 6, "reverb": 10}]
    for kn in sets:
        f, q = parts(kn); flat, aw = total(f, q); w = 10 ** (aweight_db(f) / 10); sh = {k: 100 * np.trapezoid(v * w, f) / aw ** 2 for k, v in q.items()}; top = sorted(sh, key=sh.get)[::-1][:5]; hot = total(*parts(kn, noisy_chip=5.0))[1]
        print(f"{json.dumps(kn):70s} {20*np.log10(flat):6.1f} dBV flat, {20*np.log10(aw):7.2f} dBV(A) (noisy chip {20*np.log10(hot):6.1f}); of the A-weighted power: " + ", ".join(f"{k} {sh[k]:.0f} %" for k in top))
