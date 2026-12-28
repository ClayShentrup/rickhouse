"""Q2 stays where its trimmer put it (SPDX-License-Identifier: AGPL-3.0-or-later), 2026-12-27; DESIGN.md, "J201 parts and Q2's bias". Its bias is stiff: it doesn't adjust itself to the part, so what it does by itself has to be small. Three readings of the built netlist:
  parts   the eight J201s of stages.py, each trimmed at 25 C to the design's drain voltage, then left alone at 0 and 50 C: the drain within LIM of the setting; the trimmer reaches every one of them with a tenth of a turn left
  sum     everything that moves the drain after the setting, each alone on the netlist's own part, added as root-sum-square: at most LIM. Beside it the plain sum, for information
  loop    the bias follower's loop with the strays of stageloop.py: 45 degrees at least
LIM: what the ear allows. At the default setting, 196 Hz, three levels 6 dB apart, .8 V at the drain moved the distortion by up to .66 points, the even harmonics by 1.04 dB, the loudness by .15 LU; allowed are .5 points, .5 dB, .3 LU, and by
straight line the even harmonics get there first, at .38 V.
    q2rest.py            the check, about two minutes
    q2rest.py plant      the same with a fixed voltage in the diode's place: it has to FAIL"""
import math, os, re, sys
if "plant" in sys.argv: os.environ["RH_Q2TRIM"] = "nodiode"
import stages as ST, stageloop as SL
from spice import run, N, D
Q = D.Q2_TRIM; VD = Q["vd"]; LIM = 0.38; DT = 25.0
def drain(p, x, temp=25, **k):
    """the drain; k: elements by name, each's value times that factor (XQ2R: the reference's voltage)"""
    t = ST.net(p, x, temp, {})
    for nm, f in k.items(): t, n = re.subn(rf"(?m)^({nm} .*?)(\S+)$", (lambda m: f"{m[0]} vr={Q['ref'] * f:.9g}") if nm == "XQ2R" else (lambda m: f"{m[1]}{float(m[2]) * f:.9g}"), t); assert n == 1, nm
    return ST.values(run(t + ".control\nop\nprint v(d2)\n.endc\n.end\n", "q2r")[1])["v(d2)"]
def main():
    bad = 0; low = 1 / 250; X = {p: ST.trim(p, {}) for p in ST.PARTS}; far = 0.0
    print(f"Q2's drain, set to {VD:g} V at 25 C and left alone:")
    for p, x in X.items():
        d = [drain(p, x, tc) for tc in (0, 25, 50)]; e = max(abs(z - d[1]) for z in d); ok = e <= LIM and abs(d[1] - VD) < 0.02 and low < x < 1 - low; bad += not ok; far = max(far, e)
        print(f"  {p:17s} trimmer at {x:.3f}; {d[0]:.2f} / {d[1]:.2f} / {d[2]:.2f} V at 0 / 25 / 50 C{'' if ok else '  FAIL'}", flush=True)
    x = X["card"]; d0 = drain("card", x); by = lambda *e: max(abs(drain("card", x, 25, **k) - d0) for k in e); tc = 100e-6 * DT; up = 1 + tc
    bias = [{n: up} for n in ("RD2", "RS2A", "RS2F", "RS2B", "RQ2K", "RTQ2F", "RTQ2W", "RTQ2V")] + [dict(RTQ2A=up, RTQ2B=up)]; vj = by(dict(VJ=1.01), dict(VJ=.99)) / .01; ref = by(dict(XQ2R=1.005), dict(XQ2R=.995)) / .005
    S = {"the J201 over 0 to 50 C, the worst of the eight": far,
         "+22 V over temperature, .63 % (OUR ASSUMPTION: what its sheet leaves over the whole range, spread evenly)": vj * 0.0063,
         "the two resistors that set the +22 V, 100 ppm/C, apart": vj * 2 * tc * (1 - 1.22 / D.VJ),
         "the bias network's resistors, 100 ppm/C, each alone, root-sum-square": math.sqrt(sum(by(b) ** 2 for b in bias)),
         "the setting, .1 V of dial (assumed)": 0.10,
         "the reference over temperature, 100 ppm/C (its sheet's largest)": ref * tc,
         "the meter, .5 % (assumed)": 0.005 * VD,
         "-15 V, 2 %": by(dict(VN15=1.02), dict(VN15=.98)),
         "+15 V, 2 %": by(dict(VP15=1.02), dict(VP15=.98)),
         "the reference's aging, 120 ppm in 1000 h (typical)": ref * 120e-6}
    print("What moves it after that (V at the drain); the +22 V regulator's aging isn't in its sheet and so not here:")
    for k, v in S.items(): print(f"  {v:.3f}  {k}")
    r = math.sqrt(sum(v * v for v in S.values())); bad += r > LIM; print(f"  root-sum-square {r:.2f} V, at most {LIM:.2f}{'' if r <= LIM else '  FAIL'}; all at once in one direction {sum(S.values()):.2f}")
    q = SL.least({}, only=["Q2C"])[0]; ok = q[4] >= 45; bad += not ok; print(f"The bias follower's loop: {q[4]:.1f} degrees at {q[5] / 1e6:.2f} MHz{'' if ok else '  FAIL'}")
    print(f"q2rest: {'FAIL' if bad else 'PASS'}, {bad} rows; netlist {N.src_hash()}"); sys.exit(1 if bad else 0)
if __name__ == "__main__": main()
