"""Where power breakup begins along Master, in the full netlist (SPDX-License-Identifier: AGPL-3.0-or-later), 2026-12-24. Takes the place of stagefx.py and pclip_sur.py, which needed an engine
that is not in this tree. The playing set of powerclip.py (four hard picks, a medium one, a held low E, a held low A power chord, natural level), the first 0.35 s of each, for the chip's
largest demand is in the attack. Nominal mains, the transformer supply; every knob but Gain and Master at its default, Reverb 0.
Room: at every instant the distance between what the LM3886 is asked for and its own limit, sagging rails less dropout (xpa.x1's y, t and b); the least of it, over the limit there, in dB:
positive = under the limit. The onset is the Master at which the least room is zero: two runs that bracket it, or come near, then a straight line in dB.
    onset.py [GAIN ...]      (6 8 10)       -> work/onset.json"""
import json, os, sys, numpy as np
import kept_common as KC, powerclip as P
from kept_common import D, K
import tran, slot
SR = K.SR; GUESS = {6: 5.8, 8: 5.2, 10: 4.5}; OUT = os.path.join(KC.ROOT, "work", "onset.json")
def stim():
    x, ons = P.stim(); n = int(0.35 * SR); w = np.minimum(1, np.arange(n)[::-1] / (0.02 * SR)); o = [np.zeros(int(0.3 * SR))]
    for a in ons: a = max(int(a) - int(0.01 * SR), 0); s = x[a:a + n].copy(); s[:240] *= np.linspace(0, 1, 240); o += [s * w, np.zeros(int(0.05 * SR))]
    return np.concatenate(o) * K.VFS
def room(g, m):
    with slot.spice_slot(2): r = tran.run_segment(stim(), dict(D.DEFAULTS, reverb=0.0, gain=g, master=m), probes=("po", "sk") + P.INT, tag="ons", points="solver")
    q = r["_raw"]; k = q["_t"] > 0.25; y, t, b = (q[f"xpa.x1.{c}"][k] for c in "ytb"); u = np.where(y > 0, y / t, y / b); return float(-20 * np.log10(u.max())), r["_stamp"]
if __name__ == "__main__":
    res = {}
    for g in [int(a) for a in sys.argv[1:]] or [6, 8, 10]:
        m0 = GUESS[g]; r0, st = room(g, m0); m1 = float(np.clip(m0 + (r0 / 1.5 if abs(r0) > 0.15 else 0.3), 1, 10)); r1, _ = room(g, m1); on = m0 + r0 * (m1 - m0) / (r0 - r1); res[g] = dict(runs=[[m0, r0], [m1, r1]], onset=on, stamp=st)
        print(f"Gain {g}: room {r0:+.2f} dB at Master {m0:.2f}, {r1:+.2f} at {m1:.2f}: breakup from Master {on:.2f}   {st}", flush=True); json.dump(res, open(OUT, "w"), indent=1)
