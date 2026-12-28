"""The output switch's acoustic positions (SPDX-License-Identifier: AGPL-3.0-or-later). PROVISIONAL: the Mic (classic) curve is the
family's classic curve (Hanwell's fitted cab, tools/cab_classic.py), a minimum-phase FIR in cab_classic_fir.npy; until that fit exists, a labelled placeholder (2nd-order 90 Hz high-pass, 2nd-order 5 kHz
low-pass, 4th-order 8 kHz low-pass) stands in. Cab and SM57 follow handoffs/MIC_MODEL.md once the classic curve is fitted."""
import os, json, numpy as np
from scipy.signal import butter, sosfilt
HERE = os.path.dirname(os.path.abspath(__file__)); FIT = os.path.join(HERE, "cab_fit.json")
SR = 48000

def _peak(f0, g, q, sr=SR):
    A = 10 ** (g / 40); w = 2 * np.pi * f0 / sr; al = np.sin(w) / (2 * q); a0 = 1 + al / A
    return np.array([[(1 + al * A) / a0, -2 * np.cos(w) / a0, (1 - al * A) / a0, 1, -2 * np.cos(w) / a0, (1 - al / A) / a0]])

def sos_mic(sr=SR):
    if os.path.exists(FIT):
        p = json.load(open(FIT)); s = [butter(2, p["hp"], "hp", fs=sr, output="sos")]
        s += [_peak(f, g, q, sr) for f, g, q in p["peaks"]]
        s += [butter(2, f, "lp", fs=sr, output="sos") for f in p["lp"]]
        return np.vstack(s), p.get("trim_db", 0.0), "fit"
    return np.vstack([butter(2, 90, "hp", fs=sr, output="sos"), butter(2, 5000, "lp", fs=sr, output="sos"),
                      butter(4, 8000, "lp", fs=sr, output="sos")]), 0.0, "placeholder"

FIR = os.path.join(HERE, "cab_classic_fir.npy")   # (2026-12-04 18:10) the family's classic curve (tools/cab_classic.py); the CL DMBL
                                                   # ratio (cab_fir.npy) double-counted the speaker's impedance bump: not used
def mic(y, sr=SR):
    """Mic (classic): the family's classic close-mic curve (Hanwell's fitted cab) as a minimum-phase FIR, else the placeholder"""
    if os.path.exists(FIR):
        from scipy.signal import fftconvolve
        return fftconvolve(y, np.load(FIR))[: len(y)]
    s, trim, _ = sos_mic(sr); return sosfilt(s, y) * 10 ** (trim / 20)
