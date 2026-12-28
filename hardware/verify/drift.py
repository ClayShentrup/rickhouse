"""The whole amp's drift with temperature, by what can be heard (SPDX-License-Identifier: AGPL-3.0-or-later), 2026-12-23. The four dry DIs' hardest picks (0.4 s of
each) through the netlist at 0 and 50 C against 25 C: Rnonlin (the family's line for audible: under 0.985), third-octaves, loudness. Stiff supply; the model
cards' own temperature laws; the trimmers as set at 25 C.
  drift.py run                      three settings x 0, 25, 50 C                          -> work/drift/SETTING_TEMP.npz, kept until the sources change
  drift.py stage SETTING TEMP       each position of netlist.HEAT alone at TEMP, the rest at 25 C
  drift.py report
  drift.py old                      (RH_Q2TRIM=off RH_TAIL=off) the three settings at 25 C on the circuit before Q2's bias and the split tails   -> SETTING_old.npz
  drift.py steady                   the design against it: R 0.995 or better in every row (ruled 2026-12-23: the steady sound may not have moved)"""
import json, os, sys, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE)); sys.path[:0] = [os.path.join(ROOT, "tools"), HERE]
import tran, slot, paths, di_frames as DF, netlist as N
sys.path.insert(0, paths.suite_dir()); import perceptual as PM
SR = 48000; OUT = os.path.join(ROOT, "work", "drift"); SET = {"default": {}, "gain7": dict(gain=7), "hot": dict(gain=10, master=10, clip=6)}; LINE = 0.985
def picks():
    o = []
    for d in DF.DIS:
        s = DF.segment(d)[int(0.25 * SR):int(0.65 * SR)].copy(); r = np.linspace(0, 1, 480); s[:480] *= r; s[-480:] *= r[::-1]; o.append(s)
    return np.concatenate(o)
def go(nm, kn, temp, heat=None):
    fn = f"{OUT}/{nm}.npz"; src = N.src_hash()
    if os.path.exists(fn) and str(np.load(fn)["src"]) == src: return
    x = picks()
    with slot.spice_slot(2): r = tran.run_segment(x, kn, supply="dc", source="jack", tag="dft", os_rate=2, build_kw=dict(temp=temp, heat=heat))
    np.savez(fn, src=src, x=x, spk=r["po"] - r["sk"], stamp=r["_stamp"]); print(f"kept {nm} {r['_secs']:.0f} s  {r['_stamp']}", flush=True)
def third(y):
    f = np.fft.rfftfreq(len(y), 1 / SR); Y = np.abs(np.fft.rfft(y)) ** 2; return np.array([10 * np.log10(Y[(f >= c / 2 ** (1 / 6)) & (f < c * 2 ** (1 / 6))].sum() + 1e-20) for c in 1000 * 2.0 ** (np.arange(-10, 10) / 3)])
def line(nm, ref):
    a, b = (np.load(f"{OUT}/{k}.npz")["spk"].astype(float) for k in (ref, nm)); n = len(a) // 4; R = PM.difference_R(a, b); r = [PM.difference_R(a[i * n:(i + 1) * n], b[i * n:(i + 1) * n]) for i in range(4)]
    A = third(a); d = third(b) - A; k = A > A.max() - 40; print(f"{nm:22s} R {R:.4f}  by DI " + " ".join(f"{d_} {q:.4f}" for d_, q in zip(DF.DIS, r)) + f"  third-octaves {d[k].min():+.2f}..{d[k].max():+.2f} dB  loudness {PM.lufs(b, SR) - PM.lufs(a, SR):+.2f} LU", flush=True); return min([R] + r)
def report():
    w = {f"{s}_{t}": line(f"{s}_{t}", f"{s}_25") for s in SET for t in (0, 50) if os.path.exists(f"{OUT}/{s}_{t}.npz")}
    for f in sorted(os.listdir(OUT)):
        if " only " in f: line(f[:-4], f.split(" ")[0] + "_25")
    st = {str(np.load(f"{OUT}/{f}")["stamp"]) for f in os.listdir(OUT) if "_old" not in f and " only " not in f}; m = min(w, key=w.get)
    print(f"drift: {'inaudible' if w[m] >= LINE else 'AUDIBLE'}, {len(w)} of {2 * len(SET)} rows; least R {w[m]:.4f} ({m}, single DIs included) against {LINE}   " + " | ".join(sorted(st)))
def steady():
    w = {s: line(f"{s}_25", f"{s}_old") for s in SET}; m = min(w, key=w.get)
    print(f"steady sound against the circuit before: {'PASS' if w[m] >= 0.995 else 'FAIL'}, least R {w[m]:.4f} ({m}, single DIs included) against 0.995   {np.load(f'{OUT}/{m}_25.npz')['stamp']}   old: {np.load(f'{OUT}/{m}_old.npz')['stamp']}")
if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True); c = sys.argv[1]
    if c == "run":
        for s in SET:
            for t in (25, 50, 0): go(f"{s}_{t}", SET[s], t)
    elif c == "old":
        assert os.environ.get("RH_Q2TRIM") == "off" and os.environ.get("RH_TAIL") == "off"
        for s in SET: go(f"{s}_old", SET[s], 25)
    elif c == "steady": steady()
    elif c == "stage":
        for q in N.HEAT: go(f"{sys.argv[2]} only {q} {sys.argv[3]}", SET[sys.argv[2]], 25, {q: float(sys.argv[3])})
    else: report()
