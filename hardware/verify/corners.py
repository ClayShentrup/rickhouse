"""Frequency responses at the knob corners (SPDX-License-Identifier: AGPL-3.0-or-later): pickup EMF -> speaker terminals
(Line), small signal, Treble x Bass at 0/5/10, plus Gain and Master extremes. dB re 1 kHz at the default setting."""
import os, json, numpy as np
from ac import response
FR = [50, 100, 200, 400, 800, 1600, 3200, 6400, 12800]
def line(kn):
    f, r = response(kn, ["po", "sk"], f0=20, f1=20e3, ppd=24)
    h = r["po"] - r["sk"]
    return f, 20 * np.log10(abs(h))
f, ref = line({}); r0 = np.interp(1000, f, ref)
rows = [("default", {})] + [(f"T{t} B{b}", {"treble": t, "bass": b}) for t in (0, 5, 10) for b in (0, 5, 10)] + \
       [("G10", {"gain": 10}), ("G1", {"gain": 1}), ("M10", {"master": 10}), ("M1", {"master": 1})]
print("setting   " + " ".join(f"{x:>6g}" for x in FR))
out = {}
for nm, kn in rows:
    f, db = line(kn); v = [float(np.interp(x, f, db) - r0) for x in FR]; out[nm] = v
    print(f"{nm:9s} " + " ".join(f"{x:6.1f}" for x in v))
json.dump(dict(freqs=FR, rows=out), open(os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "work", "corners.json"), "w"), indent=1)   # (2026-12-16: from the repo root, not the cwd)
