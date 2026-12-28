"""(2026-12-16) the speaker switch's MOSFETs against the IRLB4030's safe operating area (Infineon data sheet rev. 2.1, 2026-08-12,
Fig. 8, Tc = 25 C, single pulse; read off the figure at 300 dpi, log axes: points (VDS V, ID A) on each line) during the bench's
events (shortbench.py's saved trajectories). Each device's VDS and the switch current: MA drain on the amp side (po), MB drain on the
speaker side (pox), common source s. For each event (VGS above 1 V), the time the device spends above each line's current at its VDS,
counted as the longest unbroken stretch; a pulse is inside the area when that stretch is shorter than the line's duration, for every
duration from 0.1 to 10 ms: between two drawn lines the limit is interpolated in log duration (the voltage where a line drops to the
chart's 1 A floor and the current below it, both on log scales); beyond that voltage nothing is allowed (the chart says nothing below
1 A). Tc derating: the lines scale in current by (175 - Tc) / 150 for the case temperature given.
KEPT CHECK (2026-12-16, the design review; moved from the work area 2026-12-16), with shortbench.py and latch_dc.py: rerun when the
switch block, the sense resistor, the coil or the delay changes. Reads only; no simulation.
    python hardware/verify/soa.py NPZ [TC]       (NPZ: shortbench.py's work/verify_kept/shortbench/sb_<CASE>.npz; TC default 25 C)"""
import sys, numpy as np
LINES = {1e-4: [(3.0, 760), (67, 62), (87, 6.0), (100, 1.0)],
         1e-3: [(3.2, 760), (19.4, 60), (21, 18), (27.8, 6.2), (33, 2.1), (35, 1.0)],
         1e-2: [(1.2, 260), (6.8, 66), (7.8, 18), (9.5, 5.4), (11.6, 1.6), (12.4, 1.0)]}
def limit(dur, v):
    vv, ii = zip(*LINES[dur]); lv = np.log10(np.clip(v, vv[0], vv[-1]))
    i = 10 ** np.interp(lv, np.log10(vv), np.log10(ii)); return np.where(v > vv[-1], 0.0, i)
def glimit(d, v):
    ds = sorted(LINES); d = min(max(d, ds[0]), ds[-1])
    for d1, d2 in zip(ds, ds[1:]):
        if d <= d2: break
    f = np.log10(d / d1) / np.log10(d2 / d1)
    vm1, vm2 = LINES[d1][-1][0], LINES[d2][-1][0]; vmax = 10 ** ((1 - f) * np.log10(vm1) + f * np.log10(vm2))
    i1 = limit(d1, np.minimum(v, vm1)); i2 = limit(d2, np.minimum(v, vm2))
    i = 10 ** ((1 - f) * np.log10(np.maximum(i1, 1e-9)) + f * np.log10(np.maximum(i2, 1e-9)))
    return np.where(v > vmax, 0.0, i)
z = np.load(sys.argv[1]); tc = float(sys.argv[2]) if len(sys.argv) > 2 else 25.0; k = (175 - tc) / 150
t, i = z["t"], np.abs(z["i"]); dev = {"MA": np.abs(z["po"] - z["s"]), "MB": np.abs(z["pox"] - z["s"])}
on = z["vgs"] > 1.0; ed = np.flatnonzero(np.diff(on.astype(int))) + 1
starts = [e for e in ed if on[e]]
if on[0]: starts = [0] + starts
for n, a in enumerate(starts):
    b = next((e for e in ed if e > a and not on[e]), len(t) - 1); b = min(len(t) - 1, b + int(np.searchsorted(t[b:], t[b] + 2e-3)))
    m = slice(a, b + 1); out = []
    for nm, v in dev.items():
        p = v[m] * i[m]; kk = int(np.argmax(p))
        worst = []; fails = []
        for dur in np.logspace(-4, -2, 21):
            over = i[m] > k * glimit(dur, v[m]); best = cur = 0.0; tm = t[m]
            for j in range(1, len(tm)):
                cur = cur + (tm[j] - tm[j - 1]) if over[j] else 0.0; best = max(best, cur)
            if dur in (1e-4, 1e-3, 1e-2) or best >= dur:
                worst.append(f"{dur * 1e3:.3g} ms: {best * 1e3:.3f} ms {'FAIL' if best >= dur else 'ok'}")
            if best >= dur: fails.append(dur)
        out.append(f"{nm} peak {p.max():.0f} W at {v[m][kk]:.1f} V / {i[m][kk]:.2f} A; {'FAIL' if fails else 'inside'}; " + "; ".join(worst))
    print(f"event {n} at {t[a]:.4f} s (Tc {tc:g} C): " + " | ".join(out))
