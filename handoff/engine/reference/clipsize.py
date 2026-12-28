"""clipsize.py TREE ..: how big the change from Clip 0 to 6 and from 5 to 11 is, on each of the four recordings and as their mean (suite's clip_size: spectral error, thirds, loudness) beside R and apparent distortion; env GM="8/5.3 .." . STUDY"""
import sys, os, json, shutil, numpy as np; W = os.path.expanduser("~/rickhouse-eng-work/"); sys.dont_write_bytecode = True; sys.path.insert(0, W + "suite-stepped"); import amp_sanity as A
s = json.load(open(W + "engnew/spec_g12.json")); s["stepped_knobs"] = {"clip": 12}; s.setdefault("knob_ranges", {})["clip"] = [0, 11]; PM = A._perceptual(); x, cut, nm = A.clip_step_clip(); os.chdir(os.path.expanduser("~/rickhouse-eng"))
fm = lambda z: " ".join(f"{k} {v:.2f}" if isinstance(v, (int, float)) else f"{k} {v}" for k, v in z.items()); print("recordings:", nm)
for t in sys.argv[1:]:
    a = A.Amp(s, W + t + "/rickhouse_cli")
    for gm in os.environ.get("GM", "8/5.3").split():
        g, m = map(float, gm.split("/")); Y = {c: np.asarray(a.render(x, dict(s["base"], gain=g, master=m, clip=c)), float) for c in (0, 5, 6, 11)}; pd = lambda y: np.array([PM.played_pct(x[c], y[c]) for c in cut])
        for p, q in ((0, 6), (5, 11)):
            R = [PM.difference_R(Y[p][c], Y[q][c]) for c in cut]; lu = [PM.loud_delta(PM.loudness(Y[q][c]), PM.loudness(Y[p][c])) for c in cut]
            print(f"== {t} {gm} Clip {p} to {q}: R {np.mean(R):.4f} ({' '.join(f'{v:.4f}' for v in R)}); distortion {(pd(Y[q]) - pd(Y[p])).mean():+.2f} points; loudness {np.mean(lu):+.2f} LU ({' '.join(f'{v:+.2f}' for v in lu)})\n   all four: {fm(PM.clip_size([Y[p][c] for c in cut], [Y[q][c] for c in cut]))}", flush=True)
            for i, c in enumerate(cut): print(f"   recording {i + 1}: {fm(PM.clip_size([Y[p][c]], [Y[q][c]]))}", flush=True)
    shutil.rmtree(a.tmp, ignore_errors=True)
