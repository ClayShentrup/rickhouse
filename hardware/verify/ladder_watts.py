"""Watts and volts in every resistor of Clip's switch and the fixed ones they work against (SPDX-License-Identifier: AGPL-3.0-or-later), 2026-12-25, against the 0805 sheets (Yageo RT0805: 1/8 W, 150 V; Vishay TNPW0805 e3: 0.14 W for the smallest drift, 150 V).
The stage alone, its follower driven by a 220 Hz sine of 13 V peak, more than the op-amp ahead of it can give, so this is over anything the amp does with every knob at 10. Each position, held; the worst position counts. PASS: under 60 % of either.   ladder_watts.py"""
import os, sys, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import clip_turn as C
from spice import N, D
WMAX = 0.125; VMAX = 150.0; c = D.CLIPS; T = 0.5; STEP = 1 / 220 / 400
FIX = {"RPD0": "R0, under deck A", "RS1G": "Rg, under deck C", "RS1AG": "R0s, under deck B", "RS1DB": "Rd, under deck D", "RS1C": "Rc, ahead of deck D"}; best = {}
def chain(d, p):
    """the resistors of deck d that carry its current at position p: from the common end to the one that feeds p"""
    k = [q for _, q in c[d]]; return c[d][:k.index(p) + 1] if p else []
if __name__ == "__main__":
    for p in range(D.CLIP_TOP + 1):
        dk = {C.EL[d]: d for d in "ABCD"}; put = {**{C.EL[d]: C.R[d][p] for d in "ABCD"}, C.EL["E"]: C.CF[p] or 1e-15}; el = [" ".join(l.split()[:3] + [f"{put[l.split()[0]]:.9g}"]) if l.split()[0] in put else l for l in C.stage()]; ref = [l.split() for l in el if l.split()[0] in FIX or l.split()[0] in dk]; assert len(ref) == len(FIX) + 4
        nodes = sorted({x for w in ref for x in w[1:3]} - {"0"}); t, y = C.solve(el + ["VDRV gaw 0 SIN(0 13 220)"], T, STEP, nodes, C.SETS); m = t >= T - 20 / 220; v = lambda n: 0.0 * t[m] if n == "0" else y[m, nodes.index(n)]
        for n, a, b, r in (w[:4] for w in ref):
            i = (v(a) - v(b)) / float(r); ms = float(np.mean(i ** 2)); pk = float(np.abs(i).max())
            for x, nm in [(q, f"deck {dk[n]}, {q:g} ohm (to {s})") for q, s in chain(dk[n], p)] if n in dk else [(float(r), f"{n}, {float(r):g} ohm ({FIX[n]})")]:
                w0, v0, p0 = best.get(nm, (-1, 0, 0)); best[nm] = (max(w0, ms * x), max(v0, pk * x), p if ms * x > w0 else p0)
    bad = 0
    for nm, (w, u, p) in sorted(best.items(), key=lambda z: -z[1][0]): ko = w > 0.6 * WMAX or u > 0.6 * VMAX; bad += ko; print(f"  {'FAIL' if ko else 'ok  '} {nm}: {1e3 * w:.3g} mW ({100 * w / WMAX:.1f} %), {u:.3g} V peak ({100 * u / VMAX:.1f} %), most at Clip {p}")
    print(f"ladder_watts: {'FAIL' if bad else 'PASS'}: {bad} of {len(best)} over 60 % of 1/8 W or 150 V   netlist {N.src_hash()}"); sys.exit(bool(bad))
