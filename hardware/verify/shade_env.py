"""Shade's timing (SPDX-License-Identifier: AGPL-3.0-or-later): a single hard pick (the puzzle DI's held E2 at 37.40 s, 1.3 s,
+6 dB) at the edge setting, Shade 10: the control voltage vc against time, the gate's cut over time (the band-cut from
hardware/verify/shade_ac.py's table, interpolated), attack (10-90 % of the vc rise) and release (vc back to its rest + 10 %)."""
import sys, os, json, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE)); sys.path.insert(0, os.path.join(ROOT, "tools"))
import tran, di, paths
SR = 48000
kn = json.loads(sys.argv[1]) if len(sys.argv) > 1 else {"gain": 6, "master": 5, "shade": 10}
x = di.load_di(paths.di_file(paths.PUZZLE), 37.36, 1.4) * 1.6 * 2
x = np.concatenate([np.zeros(int(0.5 * SR)), x]); emf = di.emf_from_jack(x)
r = tran.run_segment(emf, kn, probes=("vc", "env", "po"), tag="shenv")
vc = r["vc"][int(0.5 * SR):]; t = np.arange(len(vc)) / SR
rest = float(np.median(r["vc"][int(0.2 * SR):int(0.45 * SR)])); pk = float(vc.max()); k = int(np.argmax(vc))
a10 = np.flatnonzero(vc > rest + 0.1 * (pk - rest))[0]; a90 = np.flatnonzero(vc > rest + 0.9 * (pk - rest))[0]
rel = np.flatnonzero(vc[k:] < rest + 0.1 * (pk - rest)); rel = (rel[0] / SR) if len(rel) else float("nan")
out = dict(knobs=kn, vc_rest=rest, vc_peak=pk, attack_10_90_ms=1e3 * (a90 - a10) / SR, release_to_10pct_s=rel,
           vc_at=[(round(s, 2), round(float(np.interp(s, t, vc)), 3)) for s in (0.005, 0.02, 0.05, 0.1, 0.2, 0.4, 0.8, 1.2)])
print(json.dumps(out, indent=1)); json.dump(out, open(os.path.join(ROOT, "work", "shade_env.json"), "w"), indent=1)
