"""Wiring on Clip's switch and its op-amps' inputs: does any position peak above the audio band, or lose treble? (SPDX-License-Identifier: AGPL-3.0-or-later), 2026-12-25.
The deck's own lines from the pad to the follower, small signal, 20 Hz to 30 MHz at every position, with or without the wires' capacitance to ground at each node of the switch (hang(): their lengths below) and 15 pF at the two high or inverting nodes that stay on the board (every combination), at each joint of the ladders' resistors (the board at the switch) 10 pF to ground and the wires that go from it to the decks, the lead
capacitors at both ends of their tolerance (the larger of 5 % and 0.25 pF) and the OPA2134's bandwidth at 5.6 and 9.6 MHz (its sheet: 8 MHz typical, no minimum).
PASS, as built (10 cm at most to a lug, 15 pF of board behind the pair's divider): nowhere more than 1 dB over the gain at 1 kHz, and 20 kHz within 0.3 dB of it.
With --wires, --stray (what the build doesn't promise): the same 1 dB, and at 10 kHz at most 0.2 dB lost and 0.1 gained; 20 kHz is printed. A loop has to stand half as long again (stageloop.py), treble only thins out.   clip_wiring.py [POS ...] [--wires 1.5] [--lead 10] [--stray 25]   (every wire that many times as long; cm to the main board; pF of board)"""
import itertools, os, re, sys, tempfile
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from spice import run, wr, N, D
AT = dict(cpp=150e-12, S1an=150e-12, S1n=150e-12, S1dv=150e-12, jo2=1e-12 * float(sys.argv[sys.argv.index("--stray") + 1] if "--stray" in sys.argv else 15), S1mn=15e-12)   # the switch's own wires (set from their lengths below); then the two nodes that stay on the board
def lib(g):
    s = N.swap(N.Deck(open(N.MODELS).read()), r"(?s)(^\.subckt OPA2134 .*?gbw=)\S+", rf"\g<1>{g:g}"); p = os.path.join(tempfile.gettempdir(), f"rickhouse_clipwiring_{os.getpid()}_{g:g}.lib"); inc = os.path.join(os.path.dirname(N.MODELS), "opamp_macro.lib")
    open(p, "w").write(re.sub(r"(?im)^(\.include\s+)\"?(?!/)(\S*opamp_macro\.lib)\"?", rf'\1"{inc}"', s)); return p
WIRE = dict(pf=1.0, deck=10.0, lead=float(sys.argv[sys.argv.index("--lead") + 1]) if "--lead" in sys.argv else 15.0, copper=10.0, lug=5.0, pad=2.0, times=float(sys.argv[sys.argv.index("--wires") + 1]) if "--wires" in sys.argv else 1.0)   # (2026-12-27) pF per cm (hook-up wire in a bundle), cm from the ladders' board to a lug, cm from it to the main board, pF of copper at a joint; pF of a lug of the switch with its wafer and of a wire's pad on a board (our assumptions: the switch's sheet gives none)
DECKS = dict(A=1, B=2, C=2, D=1); LEADS = dict(A=2, B=2, C=2, D=2)   # B and C: two decks, each with its own wire to every lug and to the common; two leads to the main board from each end of every ladder
def tail_(cm, ends): return cm * WIRE["pf"] * WIRE["times"] + ends   # one wire with what it ends on
def joint(d): return 1e-12 * (WIRE["copper"] + DECKS[d] * tail_(WIRE["deck"], WIRE["pad"] + WIRE["lug"]))   # a joint of a ladder, to ground: a wire to a lug of each deck
def hang(d): return joint(d) + 1e-12 * (DECKS[d] * tail_(WIRE["deck"], WIRE["pad"] + WIRE["lug"]) + LEADS[d] * tail_(WIRE["lead"], 2 * WIRE["pad"]))   # the ladder's far end: the wires to the commons and to the main board, and the joint the switch has put on it
BLANKET = "--blanket" in sys.argv   # 150 pF on every node of the switch, as until 2026-12-27, on top of the wires at the joints: counts them twice
AT.update({} if BLANKET else dict(cpp=hang("A"), S1an=hang("C"), S1n=hang("B"), S1dv=hang("D")))
TAIL = dict(RPDX=("A", 2), RS1X=("B", 1), RS1AF=("C", 2), RS1DT=("D", 2))   # the chain's resistors past the tap hang on this node: the pair's gate, the - inputs, the divider
def chain(w, pos):
    """a deck's lumped resistance as the ten resistors it is, each joint with its strays: those that carry the signal, then those that lie past the tap, both ends on it (the commons are joined to the ladder's far end)"""
    d, k = TAIL[w[0]]; L = D.CLIPS[d]; m = [p for _, p in L].index(pos) + 1 if pos else 0; tap = w[k]; far = w[3 - k]; o = []; a = far
    if not m: o = [" ".join(w)]
    for i, (r, _) in enumerate(L):
        b = tap if i + 1 in (m, len(L)) else f"j{d}{i}"; o += [f"{w[0]}{i} {a} {b} {r:g}"]; a = b
        if i + 1 != m: o.append(f"CJ{d}{i} {b} 0 {joint(d):g}")
    return o
def deck(pos, model):
    t = N.build(dict(clip=pos, gain=10, sag=0), supply="dc").splitlines(); i = [k for k, l in enumerate(t) if l.startswith("RPDX ")]; j = [k for k, l in enumerate(t) if l.startswith("RBP1 ")]; assert len(i) == len(j) == 1
    el = [x for l in t[i[0]:j[0]] for x in (chain(l.split(), pos) if l.split()[:1] and l.split()[0] in TAIL else [l])]; lead = {l.split()[0]: float(l.split()[3]) for l in el if l.split()[:1] in (["CS1F"], ["CS1FX"], ["CS1AC"])}; c = [f"CW{k} {n} 0 1e-16" for k, n in enumerate(AT)]
    return f"* Clip wiring\n.include {model}\nVP15 vp15 0 {D.VOP}\nVN15 vn15 0 {-D.VOP}\nVJF vj 0 {D.VJ}\nVGAO gao 0 DC 0 AC 1\n" + "\n".join(el + c) + "\n", lead
def cases(lead):
    for w in itertools.product((0, 1), repeat=len(AT)):
        for s in (-1, 1): yield w, s
def go(pos, g):
    t, lead = deck(pos, lib(g)); c = [".control", "set wr_singlescale"]; L = list(cases(lead)); tol = lambda v, s: v + s * max(0.05 * v, 0.25e-12)
    for k, (w, s) in enumerate(L):
        c += [f"alter CW{q} = {v if on else 1e-16:g}" for q, (on, v) in enumerate(zip(w, AT.values()))] + [f"alter {n} = {tol(v, s):g}" for n, v in lead.items()] + ["ac dec 24 20 30meg", f"wrdata @D@/r{k}.txt vdb(cw)"]
    d, _ = run(t + "\n".join(c + [".endc", ".end"]) + "\n", "cwir"); o = []
    for k, x in enumerate(L):
        z = np.loadtxt(os.path.join(d, f"r{k}.txt")); f, y = z[:, 0], z[:, 1] - np.interp(1000, z[:, 0], z[:, 1]); m = f >= 2e4; q = int(np.argmax(np.where(m, y, -99))); o.append((float(y[q]), float(f[q]), float(np.interp(2e4, f, y)), g, x, float(np.interp(1e4, f, y))))
    __import__("shutil").rmtree(d); return o
if __name__ == "__main__":
    bad = 0; w = v = z = 0.0; BEYOND = WIRE["times"] != 1 or AT["jo2"] != 15e-12; P = [int(a) for b, a in zip(sys.argv, sys.argv[1:]) if a.isdigit() and b not in ("--wires", "--stray", "--lead")] or list(range(D.CLIP_TOP + 1)); nm = lambda x: ("+".join(a for a, on in zip(AT, x[0]) if on) or "none") + f", lead capacitors {'high' if x[1] > 0 else 'low'}"
    for p in P:
        r = go(p, 5.6e6) + go(p, 9.6e6); a = max(r, key=lambda q: q[0]); b = max(r, key=lambda q: abs(q[2])); lo, hi = min(q[5] for q in r), max(q[5] for q in r); ko = a[0] > 1 or (lo < -0.2 or hi > 0.1 if BEYOND else abs(b[2]) > 0.3); bad += ko; w = min(w, lo); v = max(v, hi); z = max(z, abs(b[2]))
        print(f"{'FAIL' if ko else 'ok  '} Clip {p}: {a[0]:+.2f} dB at most, at {a[1] / 1e6:.2f} MHz ({nm(a[4])}, {a[3] / 1e6:g} MHz op-amp); 20 kHz {b[2]:+.3f} dB ({nm(b[4])}); 10 kHz {lo:+.3f} to {hi:+.3f}; {len(r)} cases", flush=True)
    print("to ground, pF, at a joint / at the ladder's far end: " + "; ".join(f"{d} {1e12 * joint(d):.0f} / {1e12 * hang(d):.0f}" for d in DECKS) + f"; a lug {WIRE['lug']:g}, a pad {WIRE['pad']:g}; until 2026-12-27 150 on every far end"); print(f"clip_wiring: {'FAIL' if bad else 'PASS'}, {bad} of {len(P)} positions; wires {WIRE['deck'] * WIRE['times']:g} cm to the decks, {WIRE['lead'] * WIRE['times']:g} cm to the main board, {WIRE['pf']:g} pF per cm; {1e12 * AT['jo2']:g} pF behind the pair's divider; 10 kHz {w:+.3f} to {v:+.3f} dB{' (-0.2 to +0.1)' if BEYOND else ''}, 20 kHz within {z:.3f} dB{'' if BEYOND else ' (0.3)'}   netlist {N.src_hash()}"); sys.exit(1 if bad else 0)
