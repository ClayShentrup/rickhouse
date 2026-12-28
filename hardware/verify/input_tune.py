"""Input load vs the Tele bridge pickup (SPDX-License-Identifier: AGPL-3.0-or-later): resonance frequency, peak height and
-3 dB point of the pickup + guitar (controls on 10) + cable, loaded by Rjack || Cin, for candidate loads and cable lengths."""
import sys, os, numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import design as D
def z_par(*zs): return 1 / sum(1 / z for z in zs)
def h(f, Rl, Cl, cable, vol=1.0):
    s = 2j * np.pi * f; p, g = D.PICKUP, D.GUITAR
    zsrc = z_par(s * p["L"], p["Reddy"]) + p["Rdc"]
    # guitar volume pot at fraction vol (wiper): pickup across the pot, output from the wiper
    zg = z_par(1 / (s * p["Cp"]), g["tone"] + 1 / (s * g["tone_c"]))
    rtop = max((1 - vol) * g["vol"], 1.0); rbot = max(vol * g["vol"], 1.0)
    zl = z_par(1 / (s * cable), Rl, 1 / (s * Cl)) if Cl > 0 else z_par(1 / (s * cable), Rl)
    zw = z_par(rbot, rtop + 0 * s + 0) if False else None
    # node A (pickup) loaded by zg and (rtop + (rbot || zl)); output = A * (rbot||zl)/(rtop + rbot||zl)
    zb = z_par(rbot, zl); za = z_par(zg, rtop + zb)
    return za / (zsrc + za) * zb / (rtop + zb)
f = np.geomspace(200, 12000, 2000)
def stats(H):
    db = 20 * np.log10(abs(H)); ref = np.interp(500, f, db); db -= ref
    k = np.argmax(db); m = np.flatnonzero(db < -3); m = m[m > k]
    return f[k], db[k], (f[m[0]] if len(m) else np.nan)
print("Rjack   Cin  cable  vol |  peak Hz  peak dB  -3dB Hz")
for R in (470e3, 1e6, 1.5e6):
    for C in (0, 100e-12, 220e-12, 470e-12):
        for cab in (200e-12, 300e-12, 600e-12):
            for vol in (1.0, 0.7):
                fp, pk, f3 = stats(h(f, R, C, cab, vol))
                print(f"{R/1e3:5.0f}k {C*1e12:4.0f}p {cab*1e12:4.0f}p {vol:4.1f} | {fp:7.0f} {pk:7.2f} {f3:8.0f}")
