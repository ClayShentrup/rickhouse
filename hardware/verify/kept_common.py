"""Shared setup for the kept checks (SPDX-License-Identifier: AGPL-3.0-or-later), 2026-12-16: the checks added with the staged circuit
(tpic, knobmove, powerclip, outlr, outvoice, outwin2, shortbench, soa, latch_dc) moved here from the work area when
the staged circuit was applied to the tree.

Importing this module puts the tree on sys.path and asserts that design.py, netlist.py and spice.py came from it (one imported earlier from elsewhere
is an error, not a silent mix).
Also here: the suite's onset stimulus (stim: its synthetic picks) and the short screen built from five of its picks (stim_short,
PICKS), the hot corner's knobs (KN), and humbucker (a netlist edit: the Tele bridge pickup swapped for a humbucker).

Outputs of the kept checks go under work/verify_kept/<check> (OUT_ROOT); nothing here runs a simulation.
    import kept_common as KC; from kept_common import D, N, K, S"""
import os, sys, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE))
HW = os.path.join(ROOT, "hardware")
sys.path.insert(0, HW)
import design as D, netlist as N   # noqa: E402  (cached in sys.modules: a later `import design` anywhere gets these)
sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(ROOT, "tools"))
import di   # noqa: E402
import spice as S   # noqa: E402
import slot, paths    # noqa: E402
class K:   # (2026-12-23: what these checks took from an engine that was never in this tree: the rate, the jack level at full scale, the SPICE slots)
    SR = 48000; VFS = 1.6; D = D; spice_slot = staticmethod(lambda n=2, **k: slot.spice_slot(2))
assert all(os.path.abspath(m.__file__).startswith(HW + os.sep) for m in (D, N, S)), (D.__file__, N.__file__, S.__file__)
assert os.path.abspath(di.__file__).startswith(os.path.join(ROOT, "tools") + os.sep), di.__file__
assert S.N is N and K.D is D
sys.path.insert(0, paths.suite_dir())   # (the suite's amp_sanity, for stim())
import tran   # noqa: E402,F401
OUT_ROOT = os.path.join(ROOT, "work", "verify_kept"); SR = K.SR

def humbucker(txt, pots=500e3, tone_c=22e-9):
    """swap the Tele bridge pickup for a humbucker (8.2k / 4.4 H / 470 pF, no eddy loss: UH-20's) on 500k pots and .022 uF"""
    import re
    lines = txt.split("\n"); out = []
    for l in lines:
        if l.startswith("LPU "): out.append("LPU emf pu1 4.4"); continue
        if l.startswith("RPU "): out.append("RPU pu1 jk 8.2k"); continue
        if l.startswith("RPE "): continue
        if l.startswith("CPU "): out.append("CPU jk 0 470p"); continue
        if l.startswith("RGV "): out.append(f"RGV jk 0 {pots:g}"); continue
        if l.startswith("RGT "): out.append(f"RGT jk gtc {pots:g}"); continue
        if l.startswith("CGT "): out.append(f"CGT gtc 0 {tone_c:g}"); continue
        out.append(l)
    assert sum(l.startswith(("LPU ", "RPU ", "CPU ", "RGV ", "RGT ", "CGT ")) for l in out) == 6
    return "\n".join(out)

def stim():
    """the suite's onset stimulus, its synthetic picks (A2, D3, E4 and an E5 chord at soft / medium / hard, 0.6 s apart: exactly
    amp_sanity.onset_stimulus's first segment), then 0.3 s of silence; 1.0 FS = core.VFS of pickup EMF. Returns (x, [(name, onset)])"""
    import amp_sanity as A
    assert A.SR == SR
    x, ons = A.onset_stimulus(False); n = A.ONSET_SEGMENTS["synthetic"][1]
    syn = [(nm, i) for nm, i in ons if i < n]; assert len(syn) == 12, len(syn)
    return np.concatenate([x[:n], np.zeros(int(0.3 * SR))]), syn

# the hot corner (Gain / Master / Treble / Bass / Clip 10, Sag / Shade / Reverb 0) and the short screen's picks
KN = dict(gain=10.0, master=10.0, treble=10.0, bass=10.0, clip=11.0, sag=0.0, shade=0.0, reverb=0.0)
PICKS = ("E4 medium", "A2 hard", "D3 hard", "E4 hard", "E5 chord hard")

def stim_short():
    """the short screen: the onset stimulus's E4 medium and four hard picks (PICKS), 1.5 s each (0.1 s before the pick to 1.4 s after),
    half-cosine fades at the cut edges (50 ms in, 100 ms out) and 20 ms of silence after each, 0.5 s of silence ahead and 0.2 s after.
    Returns (x, onsets)"""
    x, syn = stim(); seg = []; ons = []; pos = int(0.5 * SR)
    fi, fo = int(0.05 * SR), int(0.1 * SR)   # (half-cosine fades at the cut edges, then 20 ms of silence: a cut with a step left
    win = lambda n: 0.5 - 0.5 * np.cos(np.pi * np.arange(n) / n)   # the previous note's tail as a step and ngspice wrote no output)
    gap = int(0.02 * SR)
    for nm in PICKS:
        i = dict(syn)[nm]; a, b = i - int(0.1 * SR), i + int(1.4 * SR)
        s = x[a:b].copy(); s[:fi] *= win(fi); s[-fo:] *= win(fo)[::-1]
        seg.append(np.concatenate([s, np.zeros(gap)])); ons.append(pos + int(0.1 * SR)); pos += b - a + gap
    return np.concatenate([np.zeros(int(0.5 * SR))] + seg + [np.zeros(int(0.2 * SR))]), ons
