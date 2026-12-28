"""The four dry DIs through the netlist, by 20 ms frame (SPDX-License-Identifier: AGPL-3.0-or-later), 2026-12-23. From each DI, SECS around its loudest frame,
at the recorded level (1.6 V per full scale at the jack; tools/di.py), stiff supply.
  di_frames.py run NAME '{"gain": 3}' [NAME KNOBS ...] [--dis puzzle,rhythm,chorus,redrocks]     -> work/diframes/NAME_DI.npz, kept until the sources change
                                   --spread '{"Q5": {"beta": 1.66, "vp": -1.15}}': J201s off the typical card (netlist.spread)
  di_frames.py shade LOW HIGH      HIGH (Shade up) against LOW (Shade 0): 2-5 kHz and the 3.15 kHz third-octave at Shade's output and the speaker, on the
                                   loudest tenth of frames (hard) and the 25-50 % part (soft); frames count within 30 dB of the loudest
  di_frames.py held LOW HIGH       the same two through a held stretch (run them with --dis held): the band may not swell back
  di_frames.py agree NAME DIR      NAME here against the same run kept in another tree's DIR (its work/diframes): R of the speaker, 0.9995 or better on every DI both hold
  di_frames.py expand NAME REF     the expansion check: the speaker's level per frame against the cleanest setting's (REF). Steepest rise over 6 dB of REF
                                   (median per 1.5 dB step), and how far single frames fall under their step's median: a gate shows as both"""
import argparse, json, os, sys, numpy as np
from scipy.signal import butter, sosfiltfilt
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE)); sys.path[:0] = [os.path.join(ROOT, "tools"), os.path.dirname(HERE)]
import tran, slot, di, paths, netlist as N
SR = 48000; FR = 960; FS = 1.6; SECS = 1.0; OUT = os.path.join(ROOT, "work", "diframes"); PR = ("so", "cw", "po", "sk")
DIS = dict(puzzle="the-puzzle-remains-lead.wav", rhythm="shape-of-the-almost-rhythm.wav", chorus="shape-of-the-almost-chorus-lead.wav", redrocks="red-rocks-riff.wav")
HELD = ("chorus", 8.4, 2.0)      # the stretch held longest without a new pick in the chorus lead: where Shade's band came back up the most in the design model
def frames(x): m = len(x) // FR; return (x[:m * FR].reshape(m, FR) ** 2).mean(1)
def segment(nm):
    if nm == "held": s = di.load_di(paths.di_file(DIS[HELD[0]]), HELD[1], HELD[2]) * FS; s[:480] *= np.linspace(0, 1, 480); return s
    x = di.load_di(paths.di_file(DIS[nm])); k = int(np.argmax(frames(x))) * FR; a = min(max(k - int(0.35 * SR), 0), len(x) - int(SECS * SR)); s = x[a:a + int(SECS * SR)] * FS; n = 480
    s[:n] *= np.linspace(0, 1, n); return s
def job(nm, kn, d, slots, sp=None):
    fn = os.path.join(OUT, f"{nm}_{d}.npz"); src = N.src_hash() + (json.dumps(sp, sort_keys=True) if sp else "")
    if os.path.exists(fn) and str(np.load(fn)["src"]) == src and json.loads(str(np.load(fn)["kn"])) == kn: return
    x = segment(d)
    with slot.spice_slot(slots): r = tran.run_segment(x, kn, probes=PR, supply="dc", source="jack", tag="dif", os_rate=2, build_kw=dict(jfets=sp) if sp else None)
    np.savez(fn, src=src, kn=json.dumps(kn), stamp=r["_stamp"], x=x.astype(np.float32), so=r["so"].astype(np.float32), spk=(r["po"] - r["sk"]).astype(np.float32)); print(f"kept {nm} {d} {r['_secs']:.0f} s  {r['_stamp']}", flush=True)
def get(nm, d): return np.load(os.path.join(OUT, f"{nm}_{d}.npz"))
def have(nm): return [d for d in DIS if os.path.exists(os.path.join(OUT, f"{nm}_{d}.npz"))]
def shade(lo, hi):
    B = {"2-5 kHz": butter(2, [2000, 5000], "band", fs=SR, output="sos"), "3.15 kHz third": butter(3, [3150 * 2 ** (-1 / 6), 3150 * 2 ** (1 / 6)], "band", fs=SR, output="sos")}
    print(f"{hi} against {lo}: hard / soft, dB   ({str(get(hi, have(hi)[0])['kn'])})")
    for w in ("so", "spk"):
        for b, sos in B.items():
            o = []
            for d in have(hi):
                a, z = get(lo, d), get(hi, d); l = 10 * np.log10(frames(a["x"].astype(float)) + 1e-14); l[:2] = -200; ac = l > l.max() - 30; q = np.percentile(l[ac], [25, 50, 90])
                fa, fz = (frames(sosfiltfilt(sos, y[w].astype(float))) for y in (a, z)); r = lambda m: 10 * np.log10(fz[m].sum() / fa[m].sum()); o.append(f"{d} {r(l >= q[2]):+.1f} / {r(ac & (l >= q[0]) & (l < q[1])):+.1f}")
            print(f"   {w:3s} {b:15s} " + "   ".join(o))
def held(lo, hi):
    """through the held stretch, 60 ms after its start: the band's largest rise after a minimum, Shade up against Shade 0"""
    sos = butter(2, [2000, 5000], "band", fs=SR, output="sos"); q = []
    for n in (lo, hi):
        e = 10 * np.log10(np.convolve(frames(sosfiltfilt(sos, get(n, "held")["so"].astype(float))), np.ones(3) / 3, "same")[4:-2] + 1e-15); q.append(float((e - np.minimum.accumulate(e)).max()))
    print(f"held stretch, 2-5 kHz at Shade's output: largest rise {q[0]:.2f} dB at {lo}, {q[1]:.2f} dB at {hi}: Shade adds {q[1] - q[0]:+.2f} dB (a fixed cut's figure in the pick screen: 1.04)")
def expand(nm, ref):
    X, Y = [], []
    for d in have(nm):
        a, z = (10 * np.log10(frames(get(n, d)["spk"].astype(float))[2:] + 1e-14) for n in (ref, nm)); X.append(a); Y.append(z)
    x, y = np.concatenate(X), np.concatenate(Y); ok = x > x.max() - 45; x, y = x[ok], y[ok]; e = np.arange(x.min(), x.max() + 1.5, 1.5); i = np.digitize(x, e) - 1
    c = [k for k in range(len(e)) if (i == k).sum() >= 4]; g = np.array([np.median(x[i == k]) for k in c]); m = np.array([np.median(y[i == k]) for k in c]); s = [((m[q] - m[p]) / (g[q] - g[p]), g[p]) for p in range(len(c)) for q in range(p + 1, len(c)) if 5.5 <= g[q] - g[p] <= 8]
    dev = np.concatenate([y[i == k] - np.median(y[i == k]) for k in c]); a, b = max(s), min(s)
    print(f"{nm} against {ref}: {len(x)} frames of {', '.join(have(nm))}; steepest rise {a[0]:.2f} dB per dB at {a[1]:.0f} dBV, least {b[0]:.2f} at {b[1]:.0f}; frames under their step's median: worst {dev.min():.1f} dB, 5th percentile {np.percentile(dev, 5):.1f} dB")
def agree(nm, other):
    sys.path.insert(0, paths.suite_dir()); import perceptual as PM; r = {}
    for d in have(nm):
        f = os.path.join(other, f"{nm}_{d}.npz")
        if os.path.exists(f): a, b = np.load(f), get(nm, d); r[d] = PM.difference_R(a["spk"].astype(float), b["spk"].astype(float)); st = f"{b['stamp']}   other: {a['stamp']}"
    m = min(r, key=r.get); print(f"agree {nm}: {'PASS' if r[m] >= 0.9995 else 'FAIL'}, " + " ".join(f"{d} {q:.5f}" for d, q in r.items()) + f", limit 0.9995   {st}")
if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("what", choices=("run", "shade", "held", "expand", "agree")); ap.add_argument("args", nargs="+"); ap.add_argument("--dis", default=",".join(DIS)); ap.add_argument("--slots", type=int, default=2); ap.add_argument("--spread", type=json.loads); a = ap.parse_args(); os.makedirs(OUT, exist_ok=True)
    if a.what == "run":
        for i in range(0, len(a.args), 2):
            for d in a.dis.split(","): job(a.args[i], json.loads(a.args[i + 1]), d, a.slots, a.spread)
    else: dict(shade=shade, held=held, expand=expand, agree=agree)[a.what](*a.args)
