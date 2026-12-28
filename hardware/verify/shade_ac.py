"""Shade's band cut against its control voltage (SPDX-License-Identifier: AGPL-3.0-or-later): cw -> so with vc forced."""
import sys, numpy as np
from ac import response
for vc in (-3.2, -1.6, -1.2, -1.0, -0.8, -0.6, -0.4, -0.2, 0.0, 0.5):
    f, r = response({"shade": 5}, ["cw", "so"], extra=f"VFORCE vc 0 {vc}\n", f0=100, f1=20e3)
    d = 20 * np.log10(abs(r["so"] / r["cw"]))
    k = np.argmin(d)
    print(f"vc {vc:+.2f}: cut {d[k]:+6.2f} dB at {f[k]:6.0f} Hz; at 1k {np.interp(1000,f,d):+.2f}, 2k {np.interp(2000,f,d):+.2f}, 5k {np.interp(5000,f,d):+.2f}, 10k {np.interp(10000,f,d):+.2f}")
