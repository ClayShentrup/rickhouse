"""What a loud passage leaves behind, the family's rows beside q2bias.py recover (SPDX-License-Identifier: AGPL-3.0-or-later), 2026-12-23. A note 0.4 s, 0.5 s of it louder, the note again
0.6 s; Sag 0, Shade 0, Reverb 0, a stiff supply, the rest at the defaults; dBFS as tools/di.py (1.6 V peak at the jack).
  clip82, clip660   Gain 10, the note at -18 dBFS, the burst at -6: a clipped note. The level in each third octave within 30 dB of the loudest: within 1 dB of its own
                    settled one from 60 ms after the burst, within 0.5 dB from 150 ms, and no more than 0.2 dB past it on the other side (overshoot; the 0.2 is this file's)
  clean196          Gain 10, Clip 0, the note at -35 dBFS, the burst at -23: a clean note where Q2 works hardest; the case that must be able to fail (MEM_VAR=c47 with
                    RH_Q2TRIM=6040,47e-6: Q2's source capacitor at 47 uF)
  soft82            low E, Clip 10, Gain 10, the note at -42 dBFS, the burst at -30: a clean note. The departure from its own settled note, harmonics 1-20 together: 30 dB under the
                    note to 41 ms, 40 to 102 ms, 50 after. The same passage 38 dB lower (note -80), scaled, is taken out: that is the circuit's linear ringing, not memory
Frames are two periods at 82 Hz (24.3 ms), four at 196 Hz (20.4 ms) and 13 at 660 Hz (19.7 ms). Each note's own distortion is printed, for which rule applies (under 3 %: the clean one).
    memory.py run [CASE ...] | report        -> work/memory/CASE.npz, kept until the sources change"""
import os, sys, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE)); sys.path[:0] = [os.path.join(ROOT, "tools"), HERE]
import tran, slot
from spice import N
SR = 48000; OUT = os.path.join(ROOT, "work", "memory", os.environ.get("MEM_VAR", "")); G = dict(gain=10.0, sag=0.0, shade=0.0, reverb=0.0); END = 0.9
CASES = {"clip82": (82.41, -18, G), "clip660": (660.0, -18, G), "clean196": (196.0, -35, G), "clean196lin": (196.0, -73, G), "soft82": (82.41, -42, dict(G, clip=11.0)), "soft82lin": (82.41, -80, dict(G, clip=11.0))}
def run(nm):
    os.makedirs(OUT, exist_ok=True); fn = f"{OUT}/{nm}.npz"; src = N.src_hash()
    if os.path.exists(fn) and str(np.load(fn)["src"]) == src: return
    f, db, kn = CASES[nm]; env = np.r_[np.ones(int(.4 * SR)), np.full(int(.5 * SR), 10 ** .6), np.ones(int(.6 * SR))]; t = np.arange(len(env)) / SR
    x = 1.6 * 10 ** (db / 20) * np.convolve(env, np.ones(240) / 240, "same") * np.sin(2 * np.pi * f * t)
    with slot.spice_slot(2): r = tran.run_segment(x, kn, probes=("po", "sk"), supply="dc", source="jack", tag="mem", os_rate=2)
    np.savez(fn, src=src, y=r["po"] - r["sk"], stamp=r["_stamp"]); print("kept", nm, f"{r['_secs']:.0f} s", r["_stamp"], flush=True)
def amps(nm):
    """complex amplitudes per frame, harmonics up to 16 kHz, and the frames' centers (s after the burst)"""
    y = np.load(f"{OUT}/{nm}.npz")["y"]; f = CASES[nm][0]; per = {82.41: 2, 196.0: 4, 660.0: 13}[f]; L = per * SR / f; m = int(round(L)); K = np.arange(1, min(int(16000 / f), 60) + 1); o = []; c = []
    for i in range(int((0.55 * SR) // L)):
        a = int(END * SR) + 240 + int(round(i * L)); t = np.arange(a, a + m) / SR; u = t - t.mean(); w = 2 * np.pi * f * np.outer(t, K)
        q = np.linalg.lstsq(np.c_[np.cos(w), np.sin(w), np.ones(m), u, u * u], y[a:a + m], rcond=None)[0]; o.append(q[:len(K)] - 1j * q[len(K):2 * len(K)]); c.append((a - END * SR) / SR)
    return np.array(o), np.array(c), K * f
def report():
    bad = 0; st = set(); R = []
    for nm in [c for c in ("clip82", "clip660", "clean196", "soft82") if os.path.exists(f"{OUT}/{c}.npz")]:
        R.append(nm); A, t, F = amps(nm); s = A[-5:].mean(0); thd = 100 * np.sqrt((np.abs(s[1:]) ** 2).sum()) / abs(s[0]); st.add(str(np.load(f"{OUT}/{nm}.npz")["stamp"]))
        print(f"  {nm}: the settled note's own distortion {thd:.1f} %, H1 {abs(s[0]):.3f} V at the speaker")
        if nm.startswith("clip"):
            b = np.round(3 * np.log2(F / 1000)).astype(int); B = np.unique(b); P = lambda x: np.array([(np.abs(x[..., b == k]) ** 2).sum(-1) for k in B]).T; S = P(A[-5:]).mean(0); keep = S > S.max() * 1e-3
            e = 10 * np.log10(P(A) / S)[:, keep]; lim = np.where(t < 0.06, np.inf, np.where(t < 0.15, 1.0, 0.5)); over = np.abs(e) > lim[:, None]
            sg = np.sign(e[0]); past = np.maximum(0, -e * sg); w = t >= 0.06; ok = not over.any() and past.max() <= 0.2; bad += not ok; i = int(np.argmax(past.max(1)))
            print("     worst band per frame (dB): " + " ".join(f"{e[k, np.abs(e[k]).argmax()]:+.2f}" for k in range(12)))
            print(f"     {keep.sum()} bands; largest from 60 ms {np.abs(e[w & (t < .15)]).max():.2f} dB, from 150 ms {np.abs(e[t >= .15]).max():.2f} dB; past the settled level {past.max():.2f} dB at {1e3 * t[i]:.0f} ms  {'PASS' if ok else 'FAIL'}")
        else:
            Z, _, _ = amps(nm + "lin"); k = 10 ** (38 / 20); D = (A - s) - k * (Z - Z[-5:].mean(0)); own = lambda x: 20 * np.log10(np.sqrt((np.abs(x[:, :20]) ** 2).sum(1)) / abs(s[0])); e = own(D); raw = own(A - s)
            lim = np.where(t < 0.041, -30, np.where(t < 0.102, -40, -50)); ok = (e <= lim).all(); bad += not ok
            print("     departure (dB of the note): " + " ".join(f"{q:.1f}" for q in e[:12]) + "\n     with the linear part in:    " + " ".join(f"{q:.1f}" for q in raw[:12])); print(f"     least room {(lim - e).min():.1f} dB  {'PASS' if ok else 'FAIL'}")
    if len(R) < 4 and not os.environ.get("MEM_VAR"): bad += 4 - len(R); print(f"  only {len(R)} of 4 cases kept")
    print(f"memory: {'FAIL' if bad else 'PASS'}, {bad} of {len(R)} rows   " + " | ".join(sorted(st)))
if __name__ == "__main__":
    if sys.argv[1] == "report": report()
    else: [run(c) for c in (sys.argv[2:] or CASES)]
