"""touch.py TREE ..: how a pick leans into its held part, today (BASE) against the cures, at the default (Gain 8, Master 5.3): level at the terminals by window, less the level 300 to 600 ms after the onset; the hard, medium and real picks at three levels. STUDY"""
import sys, os, json, shutil, numpy as np; W = os.path.expanduser("~/rickhouse-eng-work/"); sys.dont_write_bytecode = True; sys.path[:0] = [W + "suite-stepped", W + "phon"]; import amp_sanity as A, vpicks as VP
s = json.load(open(W + "engnew/spec_g12.json")); s.setdefault("knob_ranges", {})["clip"] = [0, 11]; os.chdir(os.path.expanduser("~/rickhouse-eng")); SR = 48000; kn = dict(gain=8, master=5.3, treble=7.1, bass=3.3, shade=5, sag=3, reverb=0, clip=0); kn.update((k, float(v)) for k, v in (a.split("=") for a in sys.argv[1:] if "=" in a))
TR = [os.environ.get("BASE", "l3tree")] + [a for a in sys.argv[1:] if "=" not in a]; x, pos, V = VP.bank(); x = np.asarray(x, float) * (-1 if os.environ.get("TURN") else 1); WN = ((0, .005), (.005, .02), (.02, .05), (.05, .1), (.1, .2), (.2, .3)); lv = lambda y, q, a, b: 10 * np.log10(np.mean(y[q + int(a * SR):q + int(b * SR)] ** 2) + 1e-30)
Y = {}
for t in TR: am = A.Amp(s, W + t + "/rickhouse_cli"); Y[t] = np.asarray(am.render(x, kn), float); shutil.rmtree(am.tmp, ignore_errors=True)
print("==", kn, "| POLARITY TURNED" if os.environ.get("TURN") else "", "\nlean = level in the window less 300-600 ms, dB: " + " ".join(f"{a * 1e3:.0f}-{b * 1e3:.0f}" for a, b in WN) + " | change against today"); big = {t: [] for t in TR}
for p in pos:
    for i in (4, 6, 8):
        q = pos[p][i][0]; L = {t: np.array([lv(Y[t], q, a, b) - lv(Y[t], q, .3, .6) for a, b in WN]) for t in TR}; base = L[TR[0]]
        for t in TR[1:]: big[t].append((L[t] - base, p, V[p][i]))
        if p in ("red 15.99 s", "puzzle 8.66 s", "D3 hard", "A2 hard", "E4 hard", "D3 medium"): print(f"{p:14s} {V[p][i]:.2f} V  today " + " ".join(f"{v:+6.2f}" for v in base) + "".join(f" | {t} " + " ".join(f"{v:+5.2f}" for v in L[t] - base) for t in TR[1:]))
for t in TR[1:]: d = np.array([b[0] for b in big[t]]); j = np.unravel_index(np.abs(d).argmax(), d.shape); print(f"{t}: all 28 picks x 3 levels: mean change by window " + " ".join(f"{v:+.2f}" for v in d.mean(0)) + f"; largest {d[j]:+.2f} dB ({big[t][j[0]][1]}, {big[t][j[0]][2]:.2f} V, window {j[1]})")
print("the fall with the pick's level, 20-100 ms, dB, worst picks: "); f = lambda v: float((np.maximum.accumulate(v) - v).max()); D = {t: {p: f(np.array([lv(Y[t], q, .02, .1) for q, L in pos[p]])) for p in pos} for t in TR}
for t in TR: o = sorted(D[t].items(), key=lambda q: -q[1])[:6]; print(f"  {t:8s} " + "  ".join(f"{p} {v:.2f}" for p, v in o) + f" | red 15.99 s {D[t]['red 15.99 s']:.2f}")
