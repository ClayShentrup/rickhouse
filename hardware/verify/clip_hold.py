"""Clip's hold and audibility on the full netlist in ngspice (SPDX-License-Identifier: AGPL-3.0-or-later). For each context and
DI excerpt: Clip 0 / 5 / 10 rendered, plus the Clip 0 setting fed 40 dB down (the linear reference); on the Mic output: perceived
distortion (pdl) at each step, loudness (BS.1770) change, and the difference R of each half (perceptual.py: audible under 0.985).
    clip_hold.py TAG 'contexts json' 'dis json'   -> work/clip_hold_TAG.json"""
import sys, os, json, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE)); sys.path.insert(0, os.path.join(ROOT, "tools"))
import tran, di, cab, measure as M
PM = M.PM; SR = 48000
tag = sys.argv[1]; ctxs = json.loads(sys.argv[2]); dis = json.loads(sys.argv[3])
out = []
for cn, kn in ctxs.items():
    for dn, (path, st, du) in dis.items():
        pre = 0.6; x = di.load_di(os.path.expanduser(path), st - pre, du + pre) * 1.6; x[:4800] *= np.linspace(0, 1, 4800)
        x = np.concatenate([np.zeros(int(0.4 * SR)), x]); emf = di.emf_from_jack(x); n0 = int((0.4 + pre) * SR)
        ys = {}
        for c in (0, 6, 11):
            r = tran.run_segment(emf, dict(kn, clip=c), probes=("po", "sk"), tag=f"c{c}"); ys[c] = cab.mic(r["po"] - r["sk"])[n0:]
        r = tran.run_segment(emf * 0.01, dict(kn, clip=0), probes=("po", "sk"), tag="lin"); yl = cab.mic(r["po"] - r["sk"])[n0:] * 100
        row = dict(context=cn, knobs=kn, di=dn, pdl={c: M.pdl(ys[c], yl) for c in ys}, lufs={c: PM.lufs(ys[c]) for c in ys},
                   R05=PM.difference_R(ys[0], ys[5]), R510=PM.difference_R(ys[5], ys[10]), R010=PM.difference_R(ys[0], ys[10]))
        row["dpdl10"] = row["pdl"][10] - row["pdl"][0]; row["dpdl5"] = row["pdl"][5] - row["pdl"][0]
        row["dlu10"] = row["lufs"][10] - row["lufs"][0]; row["dlu5"] = row["lufs"][5] - row["lufs"][0]
        out.append(row); print(json.dumps({k: (round(v, 4) if isinstance(v, float) else v) for k, v in row.items() if k not in ("pdl", "lufs", "knobs")}), "pdl0 %.1f" % row["pdl"][0], flush=True)
        json.dump(out, open(os.path.join(ROOT, "work", f"clip_hold_{tag}.json"), "w"), indent=1)
