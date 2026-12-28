"""What the capacitors' leakage puts on the contacts that move (SPDX-License-Identifier: AGPL-3.0-or-later), 2026-12-25; DESIGN.md, "Film capacitors' leakage".
Every capacitor in the whole amp's netlist, film at its bound and electrolytic (0.03 CV bipolar, 0.01 CV polar, times 3.5 at 70 C), as a resistor at its bound across it, one at a time and then all, in the whole amp's operating point at every position of Clip, every op-amp's and the chip's offset at its sheet's maximum, both signs (without them most capacitors have nothing across them). For each:
  Clip    the DC its leakage adds behind the switch, how much of that changes between one position and the next, and what such a change makes at the speaker (Treble, Bass, Master, Reverb 10; its peak from 20 Hz to 20 kHz)
  switch  the DC it adds at the speaker, which the speaker switch opens and closes on: a click of 2.86 times that at most (offset_dc.py)
A capacitor over a third of 8.67 mV on either is to be polypropylene (the family's rule).    film_leak.py"""
import re, sys, numpy as np
import clip_turn as C
from clip_turn import N, D
from spice import run
LIM = 8.67e-3 / 3
def one(t, ask, near=None):
    """an operating point; if the solver doesn't find it by itself, once more from another one's node voltages (near)"""
    for seed in ("", ".nodeset " + " ".join(f"v({k})={x:.8g}" for k, x in near.items() if k != "0") + "\n") if near else ("",):
        try: o = run(t + seed + ".control\nop\nprint " + " ".join(f"v({z})" for z in ask) + "\n.endc\n.end\n", "capleak")[1]; break
        except Exception as e: err = e; continue
    else: raise err
    return dict({k: float(x) for k, x in re.findall(r"^v\(([^)]+)\) = (\S+)", o, re.M)}, **{"0": 0.0})
def nodes(t):
    """every node of the netlist's top level"""
    o = set(); sub = False
    for l in t.splitlines():
        w = l.split()
        if not w or w[0][0] in "*+.": sub = (sub or w[0].lower() == ".subckt") and w[0].lower() != ".ends" if w else sub; continue
        if sub: continue
        n = {"R": 2, "C": 2, "L": 2, "D": 2, "V": 2, "I": 2, "B": 2, "J": 3, "Q": 3, "E": 2, "G": 2}.get(w[0][0].upper(), len(w) - 2 if w[0][0].upper() == "X" else 0); o |= {z for z in w[1:1 + n] if z != "0" and re.fullmatch(r"[A-Za-z]\w*", z)}
    return sorted(o)
def op(clip, sg):
    """({capacitor: (what, ohms, its nodes)}, {left out: why}, {capacitor: volts across it}, {none, each, all: (DC behind Clip, DC at the speaker)})"""
    t = N.build(dict(clip=clip), supply="dc", offset=sg); caps, out = C.caps(t)
    el = {k: f"RLKX{k} {q[2]} {q[3]} {q[1]:.6g}\n" for k, q in caps.items()}; v = one(t, nodes(t)); y = {"none": v}
    for k, q in caps.items():
        for f in (1, 0.97, 0.94, 0.9):   # a leak the solver finds no point for: a little more of it
            try: y[k] = one(t + el[k].replace(f"{q[1]:.6g}", f"{q[1] * f:.6g}"), ("cw", "po", "sk"), v); break
            except Exception as e:
                if f == 0.9 or "fallback" not in str(e): raise
    for f in (1, 0.97, 0.94, 0.9):
        try: y["all"] = one(t + "".join(e.replace(f"{caps[k][1]:.6g}", f"{caps[k][1] * f:.6g}") for k, e in el.items()), ("cw", "po", "sk"), v); break
        except Exception as e:
            if f == 0.9 or "fallback" not in str(e): raise
    return caps, out, {k: v[q[2].lower()] - v[q[3].lower()] for k, q in caps.items()}, {k: (x["cw"], x["po"] - x["sk"]) for k, x in y.items()}
if __name__ == "__main__":
    G = max((C.tail(reverb=rv) for rv in (0, 10)), key=lambda h: np.abs(h[1]).max()); s = np.r_[np.zeros(4800), np.ones(19200)]; bp = C.butter(1, [20, 20e3], "bp", fs=C.SR, output="sos"); K = float(np.abs(C.sosfiltfilt(bp, C.through(s, G))).max())
    R = {sg: [op(p, sg) for p in range(N.D.CLIP_TOP + 1)] for sg in (1, -1)}; bad = 0; rows = []; R0 = R[1][0]
    print(f"a step of 1 mV behind Clip's switch makes {K:.1f} mV at the speaker at most")
    for k in [*R0[0], "all"]:
        cw = {sg: [r[3][k][0] - r[3]["none"][0] for r in x] for sg, x in R.items()}; m = max(abs(b - a) for x in cw.values() for a, b in zip(x, x[1:])) * K; sp = max(abs(r[3][k][1] - r[3]["none"][1]) for x in R.values() for r in x); ko = k != "all" and max(m, 2.86 * sp) > LIM; bad += ko; q = R0[0].get(k)
        rows.append((max(m, 2.86 * sp), ko, k, q, max((r[2][k] for x in R.values() for r in x), key=abs) if q else 0, max((z for x in cw.values() for z in x), key=abs), m, sp))
    for x, ko, k, q, v, cw, m, sp in sorted(rows, key=lambda r: -r[0]): print(f"  {'FAIL' if ko else 'ok  '} {k:7s} {(q[0] + ', ' + format(q[1] / 1e6, '.3g') + ' Mohm, ' + format(v, '+.2f') + ' V across it') if q else 'at once':48s}: behind Clip {1e3 * cw:+.4f} mV; one position to the next {1e3 * m:.3f} mV at the speaker; standing at the speaker {1e3 * sp:.4f} mV, opened on {2.86e3 * sp:.3f}")
    print("  left out: " + "; ".join(f"{why}: {' '.join(k for k, x in R0[1].items() if x == why)}" for why in dict.fromkeys(R0[1].values())))
    print(f"film_leak: {'FAIL' if bad else 'PASS'}, {bad} of {len(R0[0])} over a third of the limit, {1e3 * LIM:.2f} mV   netlist {N.src_hash()}"); sys.exit(1 if bad else 0)
