"""Infrasonic from knob moves at the hot corner (SPDX-License-Identifier: AGPL-3.0-or-later). KEPT CHECK (2026-12-15, the design review;
moved from the work area 2026-12-16): rerun when anything that sets the infrasonic at the speaker changes.
Every level-moving knob (Gain, Master, Treble, Bass, Clip, Shade, Sag), both directions, on the tree's circuit (design.py's defaults:
Q2's gate follower, the OPA1655 at 100R, is the design, so the work area's F55 edit is no longer applied; Sag 0 / Shade 0 / Reverb 0
except the knob moved). Each run moves one knob from the hot corner's value to the other end and back three times: at rest (0.5 s and 2.0 s) and during an
A2 hard pick at natural level (picks at 3.5 s and 5.5 s) and at +12 dB (7.5 s and 9.5 s), each move 0.15 s after its pick, every move 20 ms (tanh, tau 5 ms). The
pots' resistors become B-sources R(t) between their two settings; a capacitor that differs (Clip's steps) is two capacitors, each behind a
switched conductance (1 kS on / 1 nS off). Reported: the speaker (po - sk) low-passed at 20 Hz (4th-order Butterworth, zero phase), its
peak in the 1.5 s after each move, against the limit 2.25 V, and the same windows on a run with no move (the picks' own share).
    python hardware/verify/knobmove.py run KNOB        (KNOB: base | gain | master | treble | bass | clip | shade | sag)
    python hardware/verify/knobmove.py report
Writes work/verify_kept/knobmove/<KNOB>.npz (KM_OUT overrides the folder)."""
import sys, os, re, numpy as np
import kept_common as KC
from kept_common import D, N, K
import tran
from scipy.signal import butter, sosfiltfilt
OUT = os.environ.get("KM_OUT", os.path.join(KC.OUT_ROOT, "knobmove")); SR = K.SR; LIM = 2.25
HOT = dict(KC.KN)   # gain / master / treble / bass 10, clip 11, sag / shade / reverb 0
OTHER = dict(gain=0.0, master=0.0, treble=0.0, bass=0.0, clip=0.0, shade=10.0, sag=10.0)
KNOBS = tuple(OTHER)
T_MOVE = (0.5, 2.0, 3.65, 5.65, 7.65, 9.65); T_PICK = (3.5, 5.5, 7.5, 9.5); PICK_DB = (0, 0, 12, 12); TAU = 5e-3; T_END = 11.3
def stim():
    x, syn = KC.stim(); i = dict(syn)["A2 hard"]; seg = x[i - int(0.05 * SR): i + int(1.45 * SR)].copy()
    n = int(0.05 * SR); seg[:n] *= 0.5 - 0.5 * np.cos(np.pi * np.arange(n) / n); seg[-n:] *= (0.5 - 0.5 * np.cos(np.pi * np.arange(n) / n))[::-1]
    e = np.zeros(int(T_END * SR))
    for tp, g in zip(T_PICK, PICK_DB): a = int(tp * SR) - int(0.05 * SR); e[a:a + len(seg)] += seg * 10 ** (g / 20)
    return e * K.VFS
def sw(sign):   # 1 in the moved state (between moves 1-2, 3-4, 5-6), else 0
    s = lambda t: f"0.5*(1+tanh((time-{t})/{TAU}))"
    return "(" + "".join(("+" if i % 2 == 0 else "-") + s(t) for i, t in enumerate(T_MOVE)) + ")"
EL = re.compile(r"^([RC]\S*)\s+(\S+)\s+(\S+)\s+(\S+)\s*$")
def moved_edit(kn_a, kn_b):
    ta = N.build(kn_a, source="pickup", supply="xfmr"); tb = N.build(kn_b, source="pickup", supply="xfmr")
    la = {m.group(1): m.groups() for m in map(EL.match, ta.splitlines()) if m}; lb = {m.group(1): m.groups() for m in map(EL.match, tb.splitlines()) if m}
    rep = {}; extra = []
    for nm in sorted(set(la) | set(lb)):
        A, B = la.get(nm), lb.get(nm); n1, n2 = (A or B)[1:3]
        if A and B: assert B[1:3] == A[1:3], nm
        va, vb = (A[3] if A else None), (B[3] if B else None)
        if va == vb: continue
        S = sw(1)
        if nm[0] == "R":   # conductance between the two settings (an element absent in one setting: open)
            ga = 1 / max(float(va), 1e-3) if va else 0.0; gb = 1 / max(float(vb), 1e-3) if vb else 0.0
            line = f"B{nm} {n1} {n2} I=V({n1},{n2})*({ga:g}+({gb - ga:g})*{S})"
        else:              # each setting's capacitor behind its own switch (absent in a setting: no capacitor there)
            line = ""
            if va: line += f"{nm}A {n1} {nm.lower()}a {float(va):g}\nB{nm}SA {nm.lower()}a {n2} I=V({nm.lower()}a,{n2})*(1e-9+1e3*(1-{S}))\n"
            if vb: line += f"{nm}B {n1} {nm.lower()}b {float(vb):g}\nB{nm}SB {nm.lower()}b {n2} I=V({nm.lower()}b,{n2})*(1e-9+1e3*{S})\n"
            line = line.rstrip("\n")
        if A: rep[nm] = line
        else: extra.append(line)
    def edit(t):
        out = []
        for l in t.splitlines():
            m = EL.match(l)
            out.append(rep[m.group(1)] if m and m.group(1) in rep else l)
        return "\n".join(out + extra) + "\n"   # (the work area applied cand.py's F55 here: the tree's Q2 follower is that circuit)
    return edit, sorted(rep) + [x.split()[0] for x in extra]
def run(knob):
    os.makedirs(OUT, exist_ok=True); f = f"{OUT}/{knob}.npz"
    if os.path.exists(f): return
    e = stim()
    if knob == "base":
        edit, changed = None, []   # (the tree's circuit as built: Q2's follower is the work area's F55)
    else:
        kb = dict(HOT, **{knob: OTHER[knob]}); edit, changed = moved_edit(dict(HOT), kb)
    with K.spice_slot(n=3, low=False):
        r = tran.run_segment(e, dict(HOT), probes=("po", "sk", "pin", "mw"), tag=f"km_{knob}", edit=edit)
    np.savez(f, **{k: v for k, v in r.items() if not k.startswith("_")}, changed=np.array(changed), secs=r["_secs"])
    print(knob, f"{r['_secs']:.0f} s; elements moved: {', '.join(changed)}", flush=True)
WIN = ((0.45, 1.95), (1.95, 3.2), (3.6, 5.2), (5.6, 7.2), (7.6, 9.2), (9.6, 11.2))   # after each move, ending before the next event (the zero-phase filter's
                                                               # smear is ~50 ms; the picks are 0.3 s past a rest window's end)
def report():
    lp = butter(4, 20, "lp", fs=SR, output="sos")
    lf = lambda z: sosfiltfilt(lp, z["po"] - z["sk"] - (z["po"] - z["sk"])[int(0.3 * SR):int(0.45 * SR)].mean())
    pk = lambda y, w: np.abs(y[int(w[0] * SR):int(w[1] * SR)]).max()
    yb = lf(np.load(f"{OUT}/base.npz")) if os.path.exists(f"{OUT}/base.npz") else None
    if yb is not None: print("no move (the picks' own share), same windows (V): " + "  ".join(f"{pk(yb, w):.2f}" for w in WIN))
    print(f"below 20 Hz at the speaker, peak after each move (V): rest out / rest back / in an A2 hard pick at natural level out / back / the same at +12 out / back; limit {LIM} V"
          + ("; [the move's own share: the run less the no-move run]" if yb is not None else ""))
    worst = 0
    for k in KNOBS:
        if not os.path.exists(f"{OUT}/{k}.npz"): print(f"  {k}: not run"); continue
        y = lf(np.load(f"{OUT}/{k}.npz")); p = [pk(y, w) for w in WIN]; worst = max(worst, max(p))
        own = f"  [{' '.join(f'{pk(y - yb, w):.2f}' for w in WIN)}]" if yb is not None else ""
        print(f"  {k:7s} {HOT[k]:g} -> {OTHER[k]:g} -> {HOT[k]:g}: {' '.join(f'{x:.2f}' for x in p)}{own} | {'PASS' if max(p) <= LIM else 'FAIL'}")
    print(f"worst {worst:.2f} V, margin {20 * np.log10(LIM / max(worst, 1e-9)):+.1f} dB")
if __name__ == "__main__":
    if sys.argv[1] == "report": report()
    else: run(sys.argv[2])
