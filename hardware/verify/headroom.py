"""Headroom (SPDX-License-Identifier: AGPL-3.0-or-later): a hard-played DI (+6 dB over its recorded level) through the full
netlist at the corners; every op-amp output's peak against its swing limit (OPA2134 on +-15 V: +13.8 / -14.5 V into 10k), the
JFET drains' range, the LM3886's output against its rails, the tank drive current, and the speaker. Writes work/headroom.json."""
import sys, os, re, json, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE)); sys.path.insert(0, os.path.join(ROOT, "tools")); sys.path.insert(0, os.path.dirname(HERE))
import tran, di, paths, netlist as N
OPS = re.findall(r"^X(\w+) (\w+) (\w+) (\w+) (vp15) (vn15) OPA2134$", N.build({}), re.M)
outs = sorted({o for _, _, _, o, *_ in OPS})
drains = ["d1", "d2", "d3a", "d3b", "d4a", "d4b"]
sets = [json.loads(a) for a in sys.argv[1:]] or [
    {"gain": 10, "treble": 10, "bass": 10, "master": 10, "shade": 0, "clip": 0, "sag": 0},
    {"gain": 10, "treble": 10, "bass": 10, "master": 10, "shade": 0, "clip": 11, "sag": 10, "reverb": 10},
    {"gain": 3, "treble": 10, "bass": 10, "master": 10, "shade": 10, "reverb": 10}]
x = di.load_di(paths.di_file(paths.PUZZLE), 17.4, 3.6) * 1.6 * 2.0
x[:4800] *= np.linspace(0, 1, 4800); x = np.concatenate([np.zeros(19200), x]); emf = di.emf_from_jack(x)
res = []
for kn in sets:
    tk = np.random.default_rng(0).standard_normal(len(emf)) * 0.02 if kn.get("reverb", 0) else None   # a loud tank return (20 mV rms, 3x the claimed level)
    r = tran.run_segment(emf, kn, probes=tuple(outs + drains + ["po", "vps", "vns", "sk"]), currents=("VISND",), tank=tk, tag="hr")
    r = {k: (v[int(0.35 * 48000):] if isinstance(v, np.ndarray) else v) for k, v in r.items()}   # past the 0.4 s settling pad (and the decimator's start-up)
    row = dict(knobs=kn, opamp={o: [round(float(r[o].min()), 2), round(float(r[o].max()), 2)] for o in outs},
               drains={d: [round(float(r[d].min()), 2), round(float(r[d].max()), 2)] for d in drains},
               po=[round(float(r["po"].min()), 2), round(float(r["po"].max()), 2)], rails=[round(float(r["vps"].min()), 2), round(float(r["vns"].max()), 2)],
               tank_ma_rms=round(1e3 * float(np.sqrt(np.mean(r["i:VISND"] ** 2))), 2), tank_ma_peak=round(1e3 * float(np.abs(r["i:VISND"]).max()), 2))
    worst = max(((max(v[1] - 13.8, -14.5 - v[0]), o) for o, v in row["opamp"].items()))
    row["worst_opamp_margin_v"] = [round(-worst[0], 2), worst[1]]
    res.append(row); print(json.dumps(row), flush=True)
    json.dump(res, open(os.path.join(ROOT, "work", "headroom.json"), "w"), indent=1)
