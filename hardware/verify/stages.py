"""Every gain stage at rest (SPDX-License-Identifier: AGPL-3.0-or-later), 2026-12-23: the expansion check's operating-point half.
Per J201 part and temperature: each stage's rest (drain V; Id as % of IDSS, small = near cutoff, over 100 = the gate conducts at rest; volts of
Vds above triode) and its small-signal gain gate to drain at 1 kHz, in circuit. Q1, Q2 and both pairs take the part at once (they are AC-coupled, so
each reads as if alone); Q2's trimmer is set at 25 C for each part and left there. Then the pairs' tails against the part's IDSS (a
tail above IDSS makes a gate conduct at full swing), Shade's Q5 at rest, and every op-amp's rest and gain with the card's parts.
Parts: "sheet" corners are the accept window's own: the family bin (beta 0.92-1.66, |Vp| 0.30-1.15) with the sheet's IDSS (0.2-1.0 mA,
read as beta Vp^2 from the same two-resistor test). The two "bin" corners have an IDSS of 0.08 and 2.2 mA: no part inside its sheet lands
there and the test rejects one that does; shown, not judged.        stages.py [--temps 25,0,50] [--knobs JSON]     flags * : gain at rest in doubt"""
import argparse, json, os, re
from spice import run, N, D
IDSS = lambda b, v: b * v * v
PARTS = {"card": (1.304, -0.5961), "sheet b1.66 I0.2": (1.66, -0.347), "sheet b0.92 I0.2": (0.92, -0.466), "sheet b1.66 I1.0": (1.66, -0.776), "sheet b0.92 I1.0": (0.92, -1.043),
         "LinearSys typ": (0.75, -1.03), "bin b0.92 Vp0.30": (0.92, -0.30), "bin b1.66 Vp1.15": (1.66, -1.15)}
ST = {"Q1": ("Q1", "d1", "g1", "s1", "g1"), "Q2": ("Q2", "d2", "g2", "s2", "g2"), "Q3": ("Q3A", "d3a", "gja", "s3a", "gja"), "Q4": ("Q4B", "d4b", "g4b", "s4", "g4a")}
def values(o): return {k.lower(): float(y) for k, y in re.findall(r"^\s*([@.\w\[\]\(\)]+) = ([-\d.e+]+)", o, re.M)}
def net(p, trim, temp, kn):
    b, v = PARTS[p]; j = {q: dict(beta=b, vp=v) for q in ("Q1", "Q2", "Q3", "Q4")}
    if trim is not None: j["Q2"]["trim"] = trim
    return N.build(kn, source="jack", supply="dc", jfets=None if p == "card" and trim is None else j, temp=temp)
def rest2(p, x, kn): return values(run(net(p, x, 25, kn) + ".control\nop\nprint v(d2)\n.endc\n.end\n", "stt")[1])["v(d2)"]
def near(p, x, kn):
    """(the trimmer's place, the drain there); where the solver finds no operating point of its own (ngrun refuses it), a place close by"""
    for d in (0, .003, -.003, .006, -.006):
        try: return x + d, rest2(p, x + d, kn)
        except Exception as e:
            if "fallback" not in str(e) or d == -.006: raise
def trim(p, kn):
    if not D.Q2_TRIM: return None
    (a, fa), (b, fb) = near(p, 0.01, kn), near(p, 0.99, kn); T = D.Q2_TRIM["vd"]
    if not fb < T < fa: return a if T >= fa else b            # out of the trimmer's reach: its end (the table then shows the drain off)
    for _ in range(12):
        m, f = near(p, 0.5 * (a + b), kn)
        if abs(f - T) < 0.01: break
        a, b = (m, b) if f > T else (a, m)
    return m
def one(p, tr, temp, kn):
    t = net(p, tr, temp, kn); nodes = sorted({n for _, d, g, s, i in ST.values() for n in (d, g, s, i)} | {"pinp", "po", "s3"})
    t += ".control\nop\nprint " + " ".join(f"v({n})" for n in nodes) + "\n" + "".join(f"print @{N.jfet(q[0])}[id]\n" for q in ST.values())
    x = values(run(t + "ac lin 1 1000 1000\n" + "".join(f"print vm({n})\n" for n in nodes) + ".endc\n.end\n", "stg")[1])
    b, v = PARTS[p]; vt = v - 2.5e-3 * (temp - 27); idss = b * 1.01 ** (-0.5 * (temp - 27)) * vt * vt; r = {}
    for q, (j, d, g, s, i) in ST.items():
        vds = x[f"v({d})"] - x[f"v({s})"]; vgs = x[f"v({g})"] - x[f"v({s})"]; idd = 1e3 * x[f"@{N.jfet(j)}[id]"]
        r[q] = dict(vd=x[f"v({d})"], id=idd, frac=idd / idss, sat=vds - (vgs - vt), gain=x[f"vm({d})"] / max(x[f"vm({i})"], 1e-30))
    r["tail3"] = 1e3 * (x["v(s3)"] + 15) / D.CLIPJ["Rt"] / idss; r["tail4"] = 1e3 * (x["v(s4)"] + 15) / D.DRV["Rt"] / idss; r["pa"] = x["vm(po)"] / x["vm(pinp)"]; return r
def opamps(kn):
    t = N.build(kn, source="jack", supply="dc"); ops = re.findall(r"^X(\w+) (\w+) (\w+) (\w+) vp15 vn15 (\w+)$", t, re.M); nodes = sorted({n for o in ops for n in (o[1], o[3])} - {"0"}) + ["vd", "vg", "sj", "vc"]
    x = values(run(t + ".control\nop\n" + "".join(f"print v({n})\n" for n in nodes) + f"print @{N.jfet('Q5')}[id]\nac lin 1 1000 1000\n" + "".join(f"print vm({n})\n" for n in nodes) + ".endc\n.end\n", "sto")[1])
    print("op-amp: rest at its output (V), level there at 1 kHz per volt at the jack (dB)"); import math
    print("  ".join(f"{o[0]} {x[f'v({o[3]})'.lower()]:+.3f} {20 * math.log10(max(x[f'vm({o[3]})'.lower()], 1e-9)):+.1f}" for o in ops))
    print(f"Shade's Q5 at rest: gate {x['v(vg)'] - x['v(sj)']:+.2f} V against Vp {PARTS['card'][1]} (off on purpose), vc {x['v(vc)']:+.2f} V")
if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--temps", default="25,0,50"); ap.add_argument("--knobs", default="{}"); a = ap.parse_args(); kn = json.loads(a.knobs); res = {}
    tr = {p: trim(p, kn) for p in PARTS}; bad = 0
    print("Q2 trimmer (0 = the reference's end, 1 = ground's):", {p: None if v is None else round(v, 3) for p, v in tr.items()})
    print("part: drain V / Id % of IDSS / V above triode / gain")
    for tc in (float(x) for x in a.temps.split(",")):
        for p in PARTS:
            r = one(p, tr[p], tc, kn); res[f"{p}@{tc:g}"] = r; c = res[f"card@{tc:g}"]
            fl = {q: r[q]["sat"] < 0.5 or r[q]["frac"] < 0.03 or r[q]["gain"] < 0.5 * c[q]["gain"] for q in ST}; bad += 0 if p.startswith("bin") else sum(fl.values())
            print(f"{tc:3g}C {p:17s} " + "  ".join(f"{q} {r[q]['vd']:5.1f} {100 * r[q]['frac']:4.0f}% {r[q]['sat']:+6.2f} {r[q]['gain']:5.2f}" + ("*" if fl[q] else " ") for q in ST) + f"  tail/IDSS Q3 {r['tail3']:.2f} Q4 {r['tail4']:.2f}", flush=True)
    opamps(kn); json.dump(res, open(os.path.join(os.path.dirname(os.path.dirname(N.HERE)), "work", "stages.json"), "w"))
    print(f"stages: {'PASS' if not bad else 'FAIL'}, {bad} rest points in doubt over {len(res)} part x temperature rows (bin-only corners not judged)"); raise SystemExit(1 if bad else 0)
