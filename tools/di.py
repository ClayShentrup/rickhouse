"""DI preparation (SPDX-License-Identifier: AGPL-3.0-or-later): a recorded DI -> volts at the jack (V_FS per 1.0 full scale) ->
the pickup's open-circuit EMF, by inverting the recording interface's load (APOLLO in design.py) on the pickup + guitar + cable
model; the EMF then drives the same pickup model loaded by Rickhouse's input in SPICE."""
import os, sys, numpy as np, soundfile as sf
from scipy.signal import resample_poly, butter, sosfiltfilt
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(os.path.dirname(HERE), "hardware"))
import design as D

def z_par(*zs): return 1 / sum(1 / z for z in zs)
def h_load(f, Rl, Cl):
    """jack voltage / EMF for a load Rl || Cl on the pickup, guitar controls on 10, and the cable"""
    s = 2j * np.pi * np.maximum(f, 1e-3); p, g = D.PICKUP, D.GUITAR
    zsrc = z_par(s * p["L"], p["Reddy"]) + p["Rdc"]
    zl = z_par(1 / (s * p["Cp"]), g["vol"], g["tone"] + 1 / (s * g["tone_c"]), 1 / (s * D.CABLE_C), Rl, 1 / (s * Cl))
    return zl / (zsrc + zl)

def h_rickhouse(f):
    i = D.IN if getattr(D, "FOLLOWER", False) else getattr(D, "IN_OLD", D.IN); s = 2j * np.pi * np.maximum(f, 1e-3)
    # the input: Rjack || Cin || (Rstop + Cc + Rbias): the bias network is ~2.2M at audio (2026-12-14: with the input follower there
    # is no stopper; the 100 nF feeds the follower's 2.2M to the gate reference, and the follower's 1.9 pF is left out)
    zin = z_par(i["Rjack"], 1 / (s * i["Cin"]), i.get("Rstop", 0.0) + 1 / (s * i["Cc"]) + i["Rbias"])
    p, g = D.PICKUP, D.GUITAR
    zsrc = z_par(s * p["L"], p["Reddy"]) + p["Rdc"]
    zl = z_par(1 / (s * p["Cp"]), g["vol"], g["tone"] + 1 / (s * g["tone_c"]), 1 / (s * D.CABLE_C), zin)
    return zl / (zsrc + zl)

def load_di(path, start=0.0, dur=None, sr_out=48000):
    x, sr = sf.read(path, always_2d=True); x = x.mean(1)
    if sr != sr_out: x = resample_poly(x, sr_out, sr)
    a = int(start * sr_out); b = len(x) if dur is None else a + int(dur * sr_out)
    return x[a:b].astype(float)

def emf_from_jack(v, sr=48000, f_lim=20000.0):
    """invert the recording interface's load: EMF = V / H_apollo, band-limited (4th-order zero-phase low-pass at f_lim)"""
    n = len(v); N = 1 << int(np.ceil(np.log2(n + sr)))
    F = np.fft.rfft(v, N); f = np.fft.rfftfreq(N, 1 / sr)
    e = np.fft.irfft(F / h_load(f, D.APOLLO["R"], D.APOLLO["C"]), N)[:n]
    return sosfiltfilt(butter(4, f_lim, fs=sr, output="sos"), e)

FEED = 8
def write_source(path, y, sr=48000, t0=0.0, hold=3):
    # (2026-12-28) filesource joins its rows by straight lines. Between rows at 48 kHz that puts images of every note around 48 kHz into the amp (a tone at f stands (f / (48000 - f))^2 under itself there: -39 dB at 5 kHz, -90 at 275 Hz),
    # and where a stage clips they fall back into the audible band. The lines also take the top off the note itself: .3 dB at 5 kHz, 1.3 at 10 kHz (sinc squared). The plug-in band-limits first; so does this now: FEED times the rate, then the lines. A wave that already comes at more than 96 kHz is written as it is.
    # (2026-12-16) XSPICE's filesource restarts its table from the first row once time passes the last row: a table ending at
    # (n - 1) / sr under a transient to n / sr stepped back to y[0] in the last sample. The table now runs `hold` samples past
    # t0 + n / sr, holding the last value (tools/ngcheck.py refuses a run whose table ends before the stop).
    y = np.asarray(y, float); y = np.r_[y, np.full(hold, y[-1])]
    if sr <= 96000: y = resample_poly(y, FEED, 1, padtype="edge"); sr = sr * FEED
    t = t0 + np.arange(len(y)) / sr
    np.savetxt(path, np.column_stack([t, y]), fmt="%.17g")   # (2026-12-09) full precision: 9-digit times collided with ngspice's grid (a timestep of ~eps x t, "timestep too small")

if __name__ == "__main__":
    f = np.array([100, 1000, 2000, 3000, 4000, 5000, 6000, 8000, 10000.])
    ha = 20 * np.log10(abs(h_load(f, D.APOLLO["R"], D.APOLLO["C"]))); hr = 20 * np.log10(abs(h_rickhouse(f)))
    for a, b, c in zip(f, ha, hr): print(f"{a:7.0f} Hz  Apollo-loaded {b:+6.2f} dB  Rickhouse-loaded {c:+6.2f} dB  diff {c-b:+6.2f}")
