"""Shade on real playing (SPDX-License-Identifier: AGPL-3.0-or-later): sections of a calibrated DI (soft / medium / hard picking),
Shade 0 vs Shade S at one setting: DIN sharpness of the Mic output (whole section and pick attacks only), the share of time the
gate is on (vc > -1 V), and the loudness change.     shade_real.py 'knobs' DI VFS 'name:start:dur,...' S"""
import sys, os, json, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE)); sys.path.insert(0, os.path.join(ROOT, "tools"))
import tran, di, cab, measure as M
kn = json.loads(sys.argv[1]); path = sys.argv[2]; vfs = float(sys.argv[3]); secs = [s.split(":") for s in sys.argv[4].split(",")]; S = float(sys.argv[5])
SR = 48000
for nm, st, du in secs:
    st, du = float(st), float(du)
    x = di.load_di(path, st - 0.5, du + 0.5) * vfs; x[:2400] *= np.linspace(0, 1, 2400); x = np.concatenate([np.zeros(19200), x]); n0 = 19200 + 24000
    xi = x[n0:]; fr = int(0.01 * SR); en = 10 * np.log10(np.array([np.mean(xi[i:i + fr] ** 2) for i in range(0, len(xi) - fr, fr)]) + 1e-12)
    ons = []
    for k in range(5, len(en)):
        if en[k] - en[k - 5:k].max() > 9 and en[k] > en.max() - 30 and (not ons or k - ons[-1] >= 12): ons.append(k)
    e = di.emf_from_jack(x); res = {}
    for sh in (0, S):
        r = tran.run_segment(e, dict(kn, shade=sh), probes=("po", "sk", "vc"), tag=f"sr{sh:g}")
        y = cab.mic(r["po"] - r["sk"])[n0:]; seg = np.concatenate([y[k * fr:k * fr + int(0.15 * SR)] for k in ons]) if len(ons) >= 4 else y
        res[sh] = (M.PM.sharpness(y), M.PM.sharpness(seg), M.PM.lufs(y), 100 * float(np.mean(r["vc"][n0:] > -1.0)))
    a, b = res[0], res[S]
    print(f"{nm:7s} picks {len(ons):3d} | sharpness whole {a[0]:.3f} -> {b[0]:.3f} ({100 * (b[0] / a[0] - 1):+.1f} %), attacks {a[1]:.3f} -> {b[1]:.3f} "
          f"({100 * (b[1] / a[1] - 1):+.1f} %) | loudness {b[2] - a[2]:+.2f} LU | gate on {b[3]:.1f} % of the time", flush=True)
