"""Shade's lock (SPDX-License-Identifier: AGPL-3.0-or-later), 2026-12-24: is every part of the knob's travel clearly heard?
  static    the cut with the JFET held fully on, from the netlist, at Shade 0 to 10 in steps of 1, for the typical J201 and the accept window's corners in its place, each with the pot at nominal and 20 % (its
            maker's tolerance) low and high
  play      real playing, from di_frames.py's runs s0g5, s2.5g5, s5g5, s7.5g5, s10g5: the loudest tenth of the 20 ms frames, at Shade's output
Measure: the largest change of any third-octave from 100 Hz to 5 kHz (each quarter of the travel, and the whole). Judged, the family's rule, on every row: 5 dB or more over the travel,
no quarter under 1 dB, none over 60 % of the quarters' sum. The steps of 1 are printed (largest over smallest), not judged.
    shade_lock.py static | play"""
import json, os, sys, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
LAWS = [("2k and 1.5k, as built", 2e3, 1.5e3), ("the pot 20 % low", 1.6e3, 1.5e3), ("the pot 20 % high", 2.4e3, 1.5e3), ("5k alone, before 12-24", 5e3, 1e12)]
def law(v, P, RL):
    """the share of the band that reaches the VCR's divider at Shade v (0-10): a linear pot P with RL from its wiper to its top, working into the divider (design.SHADE)"""
    import design as D; h = D.SHADE; L = h["Rtop"] + h["Rbot"]; a = v / 10; lo = max(a * P, 1.0); up = max((1 - a) * P, 1.0); up = up * RL / (up + RL); lo = lo * L / (lo + L); return lo / (lo + up)
FC = 100 * 2 ** (np.arange(0, 18) / 3); FC = FC[FC <= 5100]
def judge(lab, S, at):
    """S: third-octave levels (dB) at the knob settings `at`; prints the row, returns whether it fails"""
    pick = lambda v: S[at.index(v)]; q = [float(np.abs(pick(b) - pick(a)).max()) for a, b in ((0, 2.5), (2.5, 5), (5, 7.5), (7.5, 10))]; w = float(np.abs(pick(10) - pick(0)).max())
    ko = w < 5 or min(q) < 1 or max(q) > 0.6 * sum(q); print(f"  {lab:26s} whole {w:5.1f} dB; quarters " + " ".join(f"{x:4.1f}" for x in q) + "; largest share " + f"{max(q) / sum(q):.0%}{'  FAIL' if ko else ''}", flush=True); return ko
def static():
    import stages as ST; from spice import run, wr, N; bad = n = 0; at = sorted({*range(11), 2.5, 7.5}); st = None
    import design as D; P0 = D.SHADE["pot"]
    for p, q5, tol in [(p, q5, tol) for p, q5 in [("typical card", None)] + [(k, v) for k, v in ST.PARTS.items() if k.startswith("sheet")] for tol in (0, -20, 20)]:
        D.SHADE["pot"] = P0 * (1 + tol / 100); p = p + (f", pot {tol:+d} %" if tol else "")
        S = []
        for v in at:
            t = N.build({"shade": v}, supply="dc", jfets={"Q5": dict(beta=q5[0], vp=q5[1])} if q5 else None) + "VFORCE vc 0 0.55\n.ac dec 24 80 6000\n.control\nrun\nwrdata @D@/a.txt vdb(cw) vdb(so)\n.endc\n.end\n"
            d, _ = run(t, "shl"); f, (a, b) = wr(d + "/a.txt", 2); __import__("shutil").rmtree(d); S.append(np.interp(FC, f, b - a))
        bad += judge(p, S, at); n += 1; s1 = [float(np.abs(S[at.index(k + 1)] - S[at.index(k)]).max()) for k in range(10)]
        print("       steps of 1: " + " ".join(f"{x:.2f}" for x in s1) + f"; largest over smallest {max(s1) / min(s1):.1f}", flush=True)
    return bad, n
def play():
    import di_frames as F; from scipy.signal import butter, sosfiltfilt; at = [0, 2.5, 5, 7.5, 10]; bad = n = 0
    for d in F.have("s10g5"):
        Z = [F.get(f"s{v:g}g5", d) for v in at]; l = 10 * np.log10(F.frames(Z[0]["x"].astype(float)) + 1e-14); l[:2] = -200; hard = l >= np.percentile(l[l > l.max() - 30], 90)
        S = [np.array([10 * np.log10(F.frames(sosfiltfilt(butter(3, [c * 2 ** (-1 / 6), c * 2 ** (1 / 6)], "band", fs=F.SR, output="sos"), z["so"].astype(float)))[hard].mean() + 1e-20) for c in FC]) for z in Z]
        bad += judge(f"{d}, Gain 5, hard", S, at); n += 1; G = [law(v, *LAWS[0][1:]) for v in at]; k11 = list(range(11)) + [2.5, 7.5]   # other pots, by interpolation: the cut follows from the share alone
        import design as D; from scipy.interpolate import PchipInterpolator; assert (D.SHADE["pot"], D.SHADE.get("load")) == LAWS[0][1:]; f = PchipInterpolator(G, np.array(S), axis=0)
        for lab, P, RL in LAWS:
            T = [f(min(law(v, P, RL), G[-1])) for v in k11]; judge("  " + lab, T, k11); s1 = [float(np.abs(T[k + 1] - T[k]).max()) for k in range(10)]
            print("         steps of 1: " + " ".join(f"{x:.2f}" for x in s1) + f"; largest over smallest {max(s1) / min(s1):.1f}, last over smallest {s1[-1] / min(s1):.1f}", flush=True)
        print("       " + str(Z[-1]["stamp"]))
    return bad, n
if __name__ == "__main__":
    bad, n = {"static": static, "play": play}[sys.argv[1]](); print(f"shade_lock {sys.argv[1]}: {'FAIL' if bad else 'PASS'}, {bad} of {n} rows"); sys.exit(1 if bad else 0)
