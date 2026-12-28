"""The provisional Mic (classic) curve (SPDX-License-Identifier: AGPL-3.0-or-later).

Source: IK TONEX library presets "CL DMBL" and "CL DMBL (Amp)", the same captured amp with and without its cab and mics
(1x12, Electro-Voice EVM-12L, SM57 + AKG C414, per TONEX's metadata), with identical effect chains (compressor and reverb in
both). TONEX was hosted headlessly (Spotify pedalboard; the installed VST3 loaded in place; tools/cabdata/tx_render.py selects
the preset by swapping the .txp string into its state). 20 s of pink noise at -36 and -24 dBFS went through both; the cab + mic
transfer is the cross-spectrum ratio H = S(amp, full) / S(amp, amp) (Welch, 16384 points); coherence 0.97-0.99 from 100 Hz to
10 kHz. The curve: the mean of the two levels' |H| in dB, smoothed to 1/3 octave, as a 4096-tap minimum-phase FIR (cab_fir.npy).
PROVISIONAL: one capture's cab. The brief preferred a Fender-style open-back combo; the library's only Fender Amp/full preset
pair (CL TWIN, 2x12) has different modulation effects on its two sides (chorus + delay vs tremolo), so its ratio is not a cab."""
import os, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); SR = 48000; N = 4096
def curve():
    hs = []
    for L in (36, 24):
        fr, H, C = np.load(os.path.join(HERE, "cabdata", f"dmH_{L}.npy")); hs.append(20 * np.log10(H))
    h = np.mean(hs, 0); out = np.empty_like(h)
    for i, f in enumerate(fr):
        m = (fr >= f * 2 ** (-1 / 6)) & (fr <= f * 2 ** (1 / 6)); out[i] = np.mean(h[m]) if m.any() else h[i]
    return fr, out
def minphase_fir(fr, db, n=N):
    f = np.fft.rfftfreq(n, 1 / SR); mag = np.interp(f, fr, db)
    mag[f < 30] = mag[np.argmin(abs(f - 30))] - 40 * np.log10(np.maximum(30, 1) / np.maximum(f[f < 30], 1)) if (f < 30).any() else mag[f < 30]
    mag[f > 16000] = np.interp(16000, fr, db) - 60
    full = np.concatenate([mag, mag[-2:0:-1]]); c = np.fft.ifft(np.log(10 ** (full / 20))).real
    w = np.zeros(n); w[0] = 1; w[1:n // 2] = 2; w[n // 2] = 1
    return np.fft.ifft(np.exp(np.fft.fft(c * w))).real
if __name__ == "__main__":
    fr, db = curve(); ref = np.mean(db[(fr > 400) & (fr < 2000)]); db = db - ref
    h = minphase_fir(fr, db); np.save(os.path.join(HERE, "cab_fir.npy"), h)
    H = 20 * np.log10(np.abs(np.fft.rfft(h, 1 << 16))); f = np.fft.rfftfreq(1 << 16, 1 / SR)
    for q in (60, 80, 100, 150, 200, 300, 500, 800, 1200, 2000, 3000, 4000, 5000, 6400, 8000, 10000):
        print(f"{q:6d} Hz  target {np.interp(q, fr, db):+6.1f}  FIR {np.interp(q, f, H):+6.1f}")
