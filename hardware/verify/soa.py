"""(2026-12-30, R186 family port) the speaker switch's MOSFETs against the CSD19536KCS's safe operating area (TI SLPS485C, May 2024,
Fig. 4-10, Tc = 25 C, single pulse, derated linearly to Tc per TI SLUAAO2 eq. 1 via speaker_switch.soa_i()) during the bench's
events (shortbench.py's saved trajectories). Each device's VDS and the switch current: MA drain on the amp side (po), MB drain on the
speaker side (pox), common source s. For each event (VGS above 1 V), the time the device spends above each line's current at its VDS,
counted as the longest unbroken stretch; a pulse is inside the area when that stretch is shorter than the line's duration, for every
duration from 0.1 to 10 ms.
    python hardware/verify/soa.py NPZ [TC]       (NPZ: shortbench.py's work/verify_kept/shortbench/sb_<CASE>.npz; TC default 80 C)"""
import os, sys, numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "spice"))
import speaker_switch as SW
def glimit(d, v, tc=25.0):
    v = np.maximum(np.asarray(v, float), 0.1)
    return np.array([SW.soa_i(float(x), d, tc=tc) for x in v])
z = np.load(sys.argv[1]); tc = float(sys.argv[2]) if len(sys.argv) > 2 else 80.0; k = (175 - tc) / 150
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
