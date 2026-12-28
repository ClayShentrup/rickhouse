"""Mic (classic): the family's classic close-mic curve, Hanwell's fitted cab (source/dsp/Hanwell.h kCab, 1.3: an HP2, four peaks
and two LP2s fitted to four TONEX captures of 4x12 British amps; handoffs/MIC_MODEL.md section 3.2), evaluated as the analog
magnitude and made a 4096-tap minimum-phase FIR at 48 kHz (SPDX-License-Identifier: AGPL-3.0-or-later). It replaces the
provisional CL DMBL ratio, which double-counted the speaker's impedance bump (the TONEX "(Amp)" side is captured into a load,
so the full/amp ratio carries the electrical resonance our Line already has)."""
import os, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); SR = 48000
K = [140.6013, 2.0000, 686.5056, 7.5798, 4.0000, 567.7448, 12.1356, 0.3000, 5010.5535, -9.1969, 5.0000, 800.0000, -11.2974, 0.7098,
     3120.5197, 1.4142, 5553.0855, 2.5000]
def mag(f):
    s = 2j * np.pi * np.maximum(f, 1e-3); H = np.ones_like(s)
    w = 2 * np.pi * K[0]; H *= s * s / (s * s + s * w / K[1] + w * w)
    for i in (2, 5, 8, 11):
        w = 2 * np.pi * K[i]; A = 10 ** (K[i + 1] / 40); q = K[i + 2]
        H *= (s * s + s * (A / q) * w + w * w) / (s * s + s * w / (A * q) + w * w)
    for i in (14, 16):
        w = 2 * np.pi * K[i]; H *= w * w / (s * s + s * w / K[i + 1] + w * w)
    return np.abs(H)
if __name__ == "__main__":
    import fitcab
    f = np.geomspace(20, 23000, 4000); db = 20 * np.log10(mag(f)); db -= np.interp(1000, f, db)
    h = fitcab.minphase_fir(f, db); np.save(os.path.join(HERE, "cab_classic_fir.npy"), h)
    H = 20 * np.log10(np.abs(np.fft.rfft(h, 1 << 16))); fr = np.fft.rfftfreq(1 << 16, 1 / SR)
    for q in (63, 100, 125, 160, 200, 250, 400, 630, 1000, 1600, 2500, 4000, 6300, 10000):
        print(f"{q:6d} Hz  curve re 1 kHz {np.interp(q, f, db):+6.1f} dB   FIR {np.interp(q, fr, H) - np.interp(1000, fr, H):+6.1f}")
