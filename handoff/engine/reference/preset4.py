"""preset4.py: what moving Clip 4 and 5 does to a sound that stands there (P5 against the old ladder), at the preset Tight Crunch and at the default: apparent distortion, loudness, thirds, R, the four recordings. STUDY"""
import sys, os, json, numpy as np; W = os.path.expanduser("~/rickhouse-eng-work/"); sys.dont_write_bytecode = True; sys.path.insert(0, W + "suite-stepped"); import amp_sanity as A, shutil
from scipy.interpolate import PchipInterpolator as P
V = [0, 2.5, 5.6, 11.1, 19.8, 31.5, 45.1, 59.6, 73.8, 87.4, 100]; T = [0, 3.6, 7.7, 12.7, 19.6, 29.5, 42.8, 58.1, 73.7, 87.8, 100]; k = np.arange(11.); g = np.linspace(0, 10, 10001); inT = lambda t: float(np.interp(P(k, V)(t), P(k, T)(g), g))   # the trees still carry Treble's old law
s = json.load(open(W + "engnew/spec_g12.json")); s["stepped_knobs"] = {"clip": 12}; s.setdefault("knob_ranges", {})["clip"] = [0, 11]; PM = A._perceptual(); x, cut, nm = A.clip_step_clip()
TR = os.environ.get("TREE", "p6tree"); S = {"Tight Crunch": dict(gain=9.25, treble=inT(7.7), bass=1.9, shade=4, sag=0, reverb=0, master=4.3), "default": dict(gain=8, treble=inT(7.0), bass=3.3, shade=5, sag=3, reverb=0, master=5.3)}
a = {t: A.Amp(s, W + t + "/rickhouse_cli") for t in ("l3tree", TR)}; F = [1000 * 2 ** (i / 3) for i in range(-11, 10)]; SR = 48000
def th(y): p = np.abs(np.fft.rfft(y * np.hanning(len(y)))) ** 2; f = np.fft.rfftfreq(len(y), 1 / SR); return np.array([10 * np.log10(p[(f >= c * 2 ** (-1 / 6)) & (f < c * 2 ** (1 / 6))].sum() + 1e-20) for c in F])
for n, kn in S.items():
    r = {(t, c): a[t].render(x, dict(kn, clip=c)) for t, c in (("l3tree", 0), ("l3tree", 3), ("l3tree", 4), ("l3tree", 5), (TR, 3), (TR, 4), (TR, 5))}; pd = lambda y: np.array([PM.played_pct(x[c], y[c]) for c in cut])
    print(f"== {n}: played distortion, % (four recordings' mean): " + ", ".join(f"{'old' if t == 'l3tree' else 'new'} Clip {c} {pd(y).mean():.1f}" for (t, c), y in r.items()), flush=True)
    for c in (4, 5):
        o = r["l3tree", c]
        for c2 in (3, 4, 5):
            y = r[TR, c2]; lu = [PM.loud_delta(PM.loudness(y[q]), PM.loudness(o[q])) for q in cut]; d = np.array([th(y[q]) - th(o[q]) for q in cut]); lv = np.array([th(o[q]) for q in cut]); ok_ = lv >= lv.max(1, keepdims=True) - 40; m = (d * ok_).sum(0) / np.maximum(ok_.sum(0), 1); i = np.abs(m).argmax(); sz = PM.clip_size([o[q] for q in cut], [y[q] for q in cut])
            print(f"   old Clip {c} -> new Clip {c2}: R {np.mean([PM.difference_R(o[q], y[q]) for q in cut]):.4f}, loudness {np.mean(lu):+.2f} LU (largest single {lu[int(np.abs(lu).argmax())]:+.2f}), largest third {m[i]:+.2f} dB at {F[i]:.0f} Hz (single recording {d.flat[np.abs(d).argmax()]:+.2f}), distortion {(pd(y) - pd(o)).mean():+.2f} points, size {max(sz['error_pct'] / 16, sz['third_db']):.2f}", flush=True)
for v in a.values(): shutil.rmtree(v.tmp, ignore_errors=True)
