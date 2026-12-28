"""Tone knobs by quarters (SPDX-License-Identifier: AGPL-3.0-or-later): small-signal speaker response at 0 / 2.5 / 5 / 7.5 / 10
of each tone knob (others at defaults); per quarter the largest third-octave change (100 Hz - 5 kHz, the response's shape, level
removed by its 1/3-octave mean), the whole travel's, and each quarter's share. The family's rule: about 5 dB over the travel,
no quarter under 1 dB, none over 60 %."""
import numpy as np
from ac import response
fc = 100 * 2 ** (np.arange(0, 5.75, 1 / 3))
def shape(kn):
    f, r = response(kn, ["po", "sk"], f0=50, f1=10e3, ppd=24)
    h = r["po"] - r["sk"]
    db = np.interp(fc, f, 20 * np.log10(abs(h))); return db - db.mean()
for k in ("treble", "bass", "shade_static"):
    if k == "shade_static":   # Shade's depth with the gate forced fully on (its dynamic action is measured in edge_shade.py)
        S = [shape({"shade": v}) for v in (0, 2.5, 5, 7.5, 10)]
        S = []
        for v in (0, 2.5, 5, 7.5, 10):
            f, r = response({"shade": v}, ["cw", "so"], extra="VFORCE vc 0 0.55\n", f0=50, f1=10e3, ppd=24)
            d = np.interp(fc, f, 20 * np.log10(abs(r["so"] / r["cw"]))); S.append(d)
    else:
        S = [shape({k: v}) for v in (0, 2.5, 5, 7.5, 10)]
    q = [float(np.max(abs(S[i + 1] - S[i]))) for i in range(4)]; w = float(np.max(abs(S[4] - S[0])))
    print(f"{k:13s} whole {w:5.1f} dB; quarters " + " ".join(f"{x:4.1f}" for x in q) + "; shares " + " ".join(f"{x / sum(q):4.0%}" for x in q))
