#!/usr/bin/env python3
"""phonpicks: the loudness of single picks (ISO 532-1, time-varying, free field; MoSQITo's functions) for amp_sanity's never_quieter. Runs in an interpreter of
its own that has MoSQITo 1.2.1 (AMP_PHON_PYTHON), so that the suite itself needs neither it nor what it brings along.
    phonpicks.py IN.npz OUT.json     IN: y (48 kHz), picks = JSON {pick: [[first sample, length], ...]}, windows = JSON [[from s, to s], ...]
OUT: {"80|pick": [per window [phon of each entry]], "100|pick": ...}. The whole sound is played so that its loudest 20-100 ms stands at 80, then at 100 dB SPL;
the loudness over time is averaged over each window in sone, then given in phon.
MoSQITo's nonlinear time step works band by band: here all the streams go through it side by side, the short ones padded with silence, with the same arithmetic."""
import importlib, json, sys
import numpy as np
from math import exp, sqrt
FS = 48000
def phon(n): return 40 + 10 * np.log2(n) if n >= 1 else max(3.0, 40 * n ** 0.35)
def decay(cores, it=24):
    T = max(c.shape[1] for c in cores); X = np.concatenate([np.pad(c, ((0, 0), (0, T + 1 - c.shape[1]))) for c in cores]); ts, tl, tv = .005, .015, .075; dt = 1 / (2000 * it); P = (tv + tl) / (tv * ts); Q = 1 / (ts * tv); r = sqrt(P * P / 4 - Q)
    a, b = -P / 2 + r, -P / 2 - r; den = tv * (a - b); e1, e2 = exp(a * dt), exp(b * dt)
    B = [(e1 - e2) / den, ((tv * b + 1) * e1 - (tv * a + 1) * e2) / den, ((tv * a + 1) * e1 - (tv * b + 1) * e2) / den, (tv * a + 1) * (tv * b + 1) * (e1 - e2) / den, exp(-dt / tl), exp(-dt / tv)]
    out = np.empty((X.shape[0], T)); uo = np.zeros(X.shape[0]); u2 = np.zeros(X.shape[0])
    for i in range(T):
        ui = X[:, i].copy(); d = (X[:, i + 1] - ui) / it
        for j in range(it):
            if j: ui = ui + d
            hi = uo > u2; f = np.where(hi, uo * B[2] - u2 * B[3], uo * B[4]); no = np.where(f >= ui, f, ui)
            v = uo * B[0] - u2 * B[1]; n2 = np.where((ui < uo) & hi & (v <= no), v, no)
            n2 = np.where((ui >= uo) & ~((np.abs(ui - uo) < 1e-5) & (no <= u2)), (u2 - ui) * B[5] + ui, n2); uo, u2 = no, n2
            if j == 0: out[:, i] = no
    k = 0; R = []
    for c in cores: R.append(out[k:k + c.shape[0], :c.shape[1]]); k += c.shape[0]
    return R
def read(y, picks, windows):
    Z = importlib.import_module("mosqito.sq_metrics.loudness.loudness_zwtv.loudness_zwtv"); y = np.asarray(y, float)
    ref = max(np.std(y[q + 960:q + 4800]) for P in picks.values() for q, _ in P); J = []
    for spl in (80, 100):
        for k, P in picks.items():
            a = max(0, P[0][0] - 9600); b = min(len(y), P[-1][0] + P[-1][1] + 4800); s, _, _ = Z._third_octave_levels(y[a:b] * 2e-5 * 10 ** (spl / 20) / ref, FS); J.append((spl, k, a, Z._main_loudness(s, "free")))
    D = {}
    for (spl, k, a, _), c in zip(J, decay([j[3] for j in J])):
        N = Z._temporal_weighting(Z._calc_slopes(c)[0])[::4]; t = np.arange(len(N)) * .002
        D[f"{spl}|{k}"] = [[phon(float(N[(t >= (q - a) / FS + u) & (t < (q - a) / FS + min(L / FS, v))].mean())) for q, L in picks[k]] for u, v in windows]
    return D
if __name__ == "__main__":
    if len(sys.argv) != 3: sys.exit(__doc__)
    f = np.load(sys.argv[1]); json.dump(read(f["y"], json.loads(str(f["picks"])), json.loads(str(f["windows"]))), open(sys.argv[2], "w"))
