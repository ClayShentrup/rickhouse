"""Where Sag is heard: the map over Gain and Master (SPDX-License-Identifier: AGPL-3.0-or-later), 2026-12-23.
The whole netlist on the transformer supply plays one A chord moderately (peak about 0.35 V at the pickup) and once hard (1.05 V),
1.0 s each, per cell of Gain x Master, at Sag 0 / 2.5 / 5 / 7.5 / 10. Per cell and level, against Sag 0 of the same cell:
  lu        loudness change through the cab
  squash    the chord's first 30 ms over its 100-400 ms (dB): the suite's own squash measure, as a change
  sustain   the decay rate over 0.2-0.9 s (dB/s), as a change (positive: longer sustain)
  swell     how far the envelope ratio to Sag 0 climbs back after its lowest point while the chord is held (dB): the realistic-sag
            rule's dip that swells back
  droop     the LM3886's + rail: its rest value less its lowest (V)
Synthetic plucks (the suite's), so nothing recorded is needed. Writes work/sagmap.json; a cell already there is not run again unless
the sources changed.        sagmap.py [--gains 3,5,7,10] [--masters 4,6,8,10] [--jobs 2]"""
import argparse, json, os, sys, numpy as np
from concurrent.futures import ProcessPoolExecutor
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE)); sys.path[:0] = [os.path.join(ROOT, "tools"), os.path.dirname(HERE)]
import paths; sys.path.insert(0, paths.suite_dir())
import tran, slot, cab, netlist as N, measure as M
SR = 48000; SAGS = (0, 2.5, 5, 7.5, 10); LEV = {"moderate": 0.15, "hard": 0.45}; T0 = {"moderate": 0.4, "hard": 1.7}; T = 2.8
OUT = os.path.join(ROOT, "work", "sagmap.json")
def stim():
    import amp_sanity as A
    x = np.zeros(int(T * SR))
    for nm, a in LEV.items():
        c = sum(A.pluck(SR / f, 1.0, a, np.random.default_rng(5 + k)) for k, f in enumerate((110.0, 164.81, 220.0)))[:SR]
        c[-960:] *= np.linspace(1, 0, 960); i = int(T0[nm] * SR); x[i:i + len(c)] += c
    return x
def job(c):
    g, m, s = c
    with slot.spice_slot():
        r = tran.run_segment(stim(), {"gain": g, "master": m, "sag": s, "shade": 0}, probes=("po", "sk", "vps"), tag="sagmap", build_kw=None)
    y = r["po"] - r["sk"]; h = cab.mic(y); o = {}
    for nm, t0 in T0.items():
        i = int(t0 * SR); seg = h[i:i + SR]; e = lambda a, b: 10 * np.log10(np.mean(seg[int(a * SR):int(b * SR)] ** 2) + 1e-20)
        env = np.array([e(k * 0.02, (k + 1) * 0.02) for k in range(48)]); tt = (np.arange(48) + 0.5) * 0.02; w = (tt > 0.2) & (tt < 0.9)
        v = r["vps"][i:i + SR]
        o[nm] = {"lufs": float(M.PM.lufs(seg)), "squash": float(e(0, 0.03) - e(0.1, 0.4)), "decay": float(np.polyfit(tt[w], env[w], 1)[0]), "env": env.round(3).tolist(),
                 "droop": round(float(r["vps"][i - 2400:i].mean() - v.min()), 2), "peak_v": round(float(np.abs(y[i:i + SR]).max()), 2)}
    return c, o, r["_stamp"]
if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--gains", default="3,5,7,10"); ap.add_argument("--masters", default="4,6,8,10"); ap.add_argument("--jobs", type=int, default=2); a = ap.parse_args()
    G = [float(x) for x in a.gains.split(",")]; Ms = [float(x) for x in a.masters.split(",")]; src = N.src_hash()
    db = json.load(open(OUT)) if os.path.exists(OUT) else {}; db = db if db.get("sources") == src else {"sources": src, "cells": {}}
    todo = [(g, m, s) for m in reversed(Ms) for g in reversed(G) for s in SAGS if f"{g:g}/{m:g}/{s:g}" not in db["cells"]]
    with ProcessPoolExecutor(a.jobs) as ex:
        for c, o, st in ex.map(job, todo):
            db["cells"]["/".join(f"{x:g}" for x in c)] = o; db["stamp"] = st; json.dump(db, open(OUT, "w")); print(c, {k: (round(v["lufs"], 2), v["droop"], v["peak_v"]) for k, v in o.items()}, flush=True)
    print(f"{'gain':>5} {'mast':>5} {'level':>9} {'sag':>4} {'lu':>6} {'squash':>7} {'sustain':>8} {'swell':>6} {'droop':>6} {'peak V':>7}")
    for g in G:
        for m in Ms:
            for nm in LEV:
                z = db["cells"][f"{g:g}/{m:g}/0"][nm]
                for s in SAGS:
                    q = db["cells"][f"{g:g}/{m:g}/{s:g}"][nm]; d = np.array(q["env"]) - np.array(z["env"]); d = d[:45]
                    print(f"{g:5g} {m:5g} {nm:>9} {s:4g} {q['lufs'] - z['lufs']:6.2f} {q['squash'] - z['squash']:7.2f} {q['decay'] - z['decay']:8.2f} {float(np.max(d - np.minimum.accumulate(d))):6.2f} {q['droop']:6.2f} {q['peak_v']:7.2f}")
    print("stamp:", db.get("stamp"))
