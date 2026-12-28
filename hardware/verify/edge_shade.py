"""The wide edge and Shade, on the full netlist in ngspice (SPDX-License-Identifier: AGPL-3.0-or-later).

A DI phrase at pick levels L (dB re its recorded level), at one setting, with Shade at each listed value: perceived distortion
(pdl, Rnonlin against the same setting fed 40 dB down and scaled up) and DIN 45692 sharpness (perceptual.py), both on the Mic
(classic) output; also the speaker's loudness. Writes work/edge_shade_<tag>.json.
    edge_shade.py TAG '{"gain": 5.5, ...}' DI START DUR VFS 'levels' 'shades'"""
import sys, os, json, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE)); sys.path.insert(0, os.path.join(ROOT, "tools"))
import tran, di, cab, measure as M
tag, kn, path, st, du, vfs = sys.argv[1], json.loads(sys.argv[2]), sys.argv[3], float(sys.argv[4]), float(sys.argv[5]), float(sys.argv[6])
levels = [float(v) for v in sys.argv[7].split(",")]; shades = [float(v) for v in sys.argv[8].split(",")]
pre = 0.6; x = di.load_di(path, max(st - pre, 0), du + pre) * vfs; x[: int(0.1 * 48000)] *= np.linspace(0, 1, int(0.1 * 48000))
x = np.concatenate([np.zeros(int(0.4 * 48000)), x]); n0 = int((0.4 + pre) * 48000)
emf = di.emf_from_jack(x)
# pick onsets from the DI itself: 10 ms RMS rising 9 dB over its 50 ms past, at least 120 ms apart
xi = x[n0:]; fr = int(0.01 * 48000); en = 10 * np.log10(np.array([np.mean(xi[i:i + fr] ** 2) for i in range(0, len(xi) - fr, fr)]) + 1e-12)
ons = [k for k in range(5, len(en)) if en[k] - en[k - 5:k].max() > 9 and en[k] > en.max() - 30]
onsets = []
for k in ons:
    if not onsets or k - onsets[-1] >= 12: onsets.append(k)
def attack_sharp(y):
    """DIN sharpness over the first 150 ms after each pick onset (the windows concatenated)"""
    seg = np.concatenate([y[k * fr: k * fr + int(0.15 * 48000)] for k in onsets]) if onsets else y
    return M.PM.sharpness(seg)
out = dict(knobs=kn, onsets=len(onsets), di=path, start=st, dur=du, vfs=vfs, levels=levels, shades=shades, rows=[])
lin = tran.run_segment(emf * 0.01, dict(kn, shade=0), probes=("po", "sk"), tag="lin")
ylin = cab.mic(lin["po"] - lin["sk"])[n0:] * 100
for sh in shades:
    for L in levels:
        g = 10 ** (L / 20); r = tran.run_segment(emf * g, dict(kn, shade=sh), probes=("po", "sk", "vc"), tag=f"s{sh:g}L{L:g}")
        y = cab.mic(r["po"] - r["sk"])[n0:]; yl = ylin * g
        np.save(os.path.join(ROOT, "work", f"es_{tag}_s{sh:g}_L{L:g}.npy"), y.astype(np.float32))
        row = dict(shade=sh, level=L, pdl=M.pdl(y, yl), sharp=M.PM.sharpness(y), sharp_lin=M.PM.sharpness(yl), sharp_attack=attack_sharp(y),
                   lufs=M.PM.lufs(y), vc_max=float(r["vc"].max()), secs=r["_secs"])
        out["rows"].append(row); print(json.dumps(row), flush=True)
        json.dump(out, open(os.path.join(ROOT, "work", f"edge_shade_{tag}.json"), "w"), indent=1)
