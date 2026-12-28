"""a soft note right after a loud tone, whole amp in ngspice, read as the suite's after_loud reads it: soft_after.py ROOT OUT.npz ; soft_after.py report FILE...
Gain Master Treble Bass 10, Clip Sag Reverb 0, Shade 5; .5 s note alone (220 Hz, -50 dBFS), .5 s tone 55 Hz at 0 dBFS (1.6 V peak at the jack) with a 5 ms fade from 270 degrees, then .7 s note alone.
Note = half of (sound + note) less (sound - note); its level against the last four periods before the tone. Limits: 1 dB from 50 ms, .5 dB from 200 ms"""
import sys, os, numpy as np
SR = 48000; f = 220.; L = int(round(4 / f * SR)); w = np.hanning(L); n0 = n1 = SR // 2; k = int(.005 * SR); lev = lambda y, i: abs(np.sum(y[i:i + L] * w * np.exp(-2j * np.pi * f * np.arange(i, i + L) / SR)))
if sys.argv[1] == "report":
    for F in sys.argv[2:]:
        z = np.load(F); y = (z["a"] - z["b"]) / 2; e = n0 + n1; o = lev(y, n0 - L - 48); o2 = lev(y, n0 - 2 * L - 48); r = {t: 20 * np.log10(lev(y, e + int(t * SR)) / o) for t in (.05, .1, .2, .5)}
        s = (z["a"] + z["b"]) / 2; tl = s[e + int(.05 * SR):e + int(.07 * SR)]; bad = any(abs(d) > (1 if t < .2 else .5) for t, d in r.items())
        print(f"{'FAIL' if bad else 'ok  '} {F} netlist {z['h']}: the soft note " + ", ".join(f"{d:+.2f} dB at {1e3 * t:.0f} ms" for t, d in r.items()) + f"; the note alone still moving {20 * np.log10(o / o2):+.3f} dB; tone's own tail 50-70 ms after: {abs(tl).max():.2f} V")
    sys.exit()
ROOT = os.path.abspath(sys.argv[1]); out = os.path.abspath(sys.argv[2]); V = ROOT + "/hardware/verify"; sys.path.insert(0, V); os.chdir(V)
import kept_common as KC; from kept_common import N, tran
u = np.linspace(0, 1, k); t = (np.arange(n1) - n1 + k) / SR; x = np.sin(2 * np.pi * 55 * t + np.radians(270)); x[:k] *= u; x[-k:] *= u[::-1]
x = np.r_[np.zeros(n0), x, np.zeros(int(.7 * SR))]; q = 10 ** (-50 / 20) * np.sin(2 * np.pi * f * np.arange(len(x)) / SR); q[:480] *= np.linspace(0, 1, 480); S = dict(h=N.src_hash())
for nm, sg in (("a", 1), ("b", -1)):
    r = tran.run_segment((x + sg * q) * 1.6, dict(gain=10, master=10, treble=10, bass=10, clip=0, sag=0, shade=5, reverb=0), sr=SR, os_rate=4, probes=("spj", "sk"), supply="xfmr", source="jack", tag="saft"); S[nm] = np.asarray(r["spj"]) - np.asarray(r["sk"]); print(nm, r["_secs"], "s", flush=True)
np.savez(out, **S); print("SOFTAFTER DONE", S["h"])
