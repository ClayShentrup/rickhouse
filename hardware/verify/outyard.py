"""The output stage against the family's yardstick for the chip-speed and tolerance spread (SPDX-License-Identifier: AGPL-3.0-or-later).
KEPT CHECK (2026-12-16, the family rule settled on the sibling amp UH-20): rerun when anything from the power driver's output
capacitor to the speaker jack changes.

Requirement: a built unit matches the nominal amp within 0.5 dB at the 95th percentile over units, in every third-octave band up to
16 kHz (band power for a flat input, against the nominal's) and in level at 1 kHz.
  Nominal: the typical chip (LM3886, TI SNAS091C: GBW 8 MHz typical), the open-loop fit H (spice/lmac.lib's LMAC: the dominant pole
  at GBW, two poles at 3.3 MHz and one at 21 MHz, the Figure 49 fit), output resistance Ro 1 ohm, every part nominal, 10 pF between
  the chip's inputs, the coil at 30 uH / 0.040 ohm.
  Drawn per unit (distributions known, each uniform within its rating): the section's parts (resistors 1 % metal film, RZ and the
  coil's parallel 10 ohm 5 %, PP / polyester film and C0G 5 %, CPG electrolytic 20 %), the input capacitance between the chip's inputs
  5-20 pF, the coil 29-30.9 uH and 0.035-0.050 ohm (its window).
  Not drawn, the verdict must hold at each value (no published distribution): the chip at the sheet's 2 MHz minimum in every unit;
  the pole reading H and H23 (the same poles x 2/3); Ro 0.2 and 3 ohm. Four corners (H, 0.2), (H, 3), (H23, 0.2), (H23, 3), each
  scored separately; all four must pass.
  Rule 1 (the family's, for every yardstick row): per corner a bootstrap 90 % interval (3000 resamples) of the p95 of the 16 kHz
  band and of the worst band 20 Hz-16 kHz. PASS if the worst band's upper end <= 0.5 dB and the level p95 <= 0.5 dB; FAIL if the
  lower end > 0.5 dB; else more units (400, 2000, 8000); still straddling at a half-width < 0.005 dB: on the limit, not a pass.
  Typical build (reported, not gated): the same draws on the typical chip (8 MHz, H, Ro 1): the 5-20 kHz p95, the worst band and the
  part that moves it most, the level.
The flat input: an AC current into the power driver's output node (d4b), so the section sees its real source (the driver's 6.8k and
the J201's output conductance); the pickup EMF has no AC. Output: the voltage across the speaker (the jack to the sense resistor's
top), the speaker model as the load. Every ngspice run through verify/spice.py (the family run check).
    python hardware/verify/outyard.py            (writes work/verify_kept/outyard/outyard.json and one npz per corner and size)"""
import os, sys, re, json, numpy as np
import outlr as O
from kept_common import D, S, ROOT
assert D.PA_OUT, "the yardstick is for the tree's output stage (the coil): run on the defaults"
LIB = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "spice", "lmac.lib")
OUT = os.path.join(ROOT, "work", "verify_kept", "outyard"); os.makedirs(OUT, exist_ok=True)
H = (3.3e6, 21e6); H23 = (2.2e6, 14e6)
NODES = dict(CO4="d4b phx", CPH2="phx pin", RIN4="pin 0", RPH1="phx pho", RPHF="pho phn", RPHG="phn phg", CPHG="phg 0", RPAI="pho pinp",
             CPAI="pinp 0", RPF="po pn", RPG="pn pg", CPG="pg sk", RZ="po zb", CZ="zb 0", RSNS="sk 0", ROUT="spa spj", LOUT="spa slx", RLDC="slx spj")
TOL = dict(CO4=.05, CPH2=.05, RIN4=.01, RPH1=.01, RPHF=.01, RPHG=.01, CPHG=.05, RPAI=.01, CPAI=.05, RPF=.01, RPG=.01, CPG=.20, RZ=.05, CZ=.05,
           RSNS=.01, ROUT=.05)
WIN = dict(LOUT=(29e-6, 30.9e-6), RLDC=(0.035, 0.050))
BASE = O.net({}, "speaker", None, 8e6)
a = "XPA pinp pn po vps vns LM3886"; assert BASE.count(a) == 1
BASE = BASE.replace(a, "XPA pinp pn po LMAC gbw=@GBW@ a0=5.6e5 pa=@PA@ pc=@PC@ ro=@RO@\nCINLM pinp pn @CIN@")
a = "VEMF emf 0 DC 0 AC 1"; assert BASE.count(a) == 1
BASE = BASE.replace(a, "VEMF emf 0 DC 0\nIINJ 0 d4b DC 0 AC 1m").replace("\n", f"\n.include {LIB}\n", 1)
def val(k): m = re.search(rf"^{k} {NODES[k]} (\S+)$", BASE, flags=re.M); assert m, k; return float(m.group(1))
NOM = {k: val(k) for k in NODES}
assert abs(NOM["LOUT"] - 30e-6) < 1e-9 and abs(NOM["RLDC"] - 0.040) < 1e-9, (NOM["LOUT"], NOM["RLDC"])
FC = 1000 * 2 ** (np.arange(-17, 14) / 3); FC = FC[(FC >= 19) & (FC <= 20.5e3)]
I16 = int(np.argmin(abs(FC - 16e3))); M16 = FC <= 16.5e3; SEL = FC >= 4.9e3
def build(vals, gbw, poles, ro, cin):
    n = BASE.replace("@GBW@", f"{gbw:g}").replace("@PA@", f"{poles[0]:g}").replace("@PC@", f"{poles[1]:g}").replace("@RO@", f"{ro:g}").replace("@CIN@", f"{cin:g}")
    for k, v in vals.items():
        n, c = re.subn(rf"^{k} {NODES[k]} \S+$", f"{k} {NODES[k]} {v:.6g}", n, flags=re.M); assert c == 1, k
    return n + "\n.ac dec 120 14 24k\n.control\nrun\nwrdata @D@/y.txt mag(v(spj)-v(sk))\n.endc\n.end\n"
def resp(vals, gbw, poles, ro, cin):
    d, o = S.run(build(vals, gbw, poles, ro, cin), "oy"); f, (h,) = S.wr(d + "/y.txt", 1)
    for x in os.listdir(d): os.remove(os.path.join(d, x))
    os.rmdir(d)
    return f, h
def bands(f, h):
    lf = np.log(f); out = []
    for fc in FC:
        m = (f >= fc * 2 ** (-1 / 6)) & (f <= fc * 2 ** (1 / 6)); p = np.trapezoid(h[m] ** 2 * f[m], lf[m]) / np.trapezoid(f[m], lf[m]); out.append(10 * np.log10(p))
    return np.array(out)
def lvl(f, h): return 20 * np.log10(np.interp(1e3, f, h))
fn, hn = resp(NOM, 8e6, H, 1.0, 10e-12); BN = bands(fn, hn); LN = lvl(fn, hn)
def draws(n):
    rng = np.random.default_rng(1216); out = []
    for _ in range(n):
        v = {k: NOM[k] * (1 + rng.uniform(-t, t)) for k, t in TOL.items()}
        for k, (lo, hi) in WIN.items(): v[k] = rng.uniform(lo, hi)
        out.append((v, rng.uniform(5e-12, 20e-12)))
    return out
def run(nmc, gbw, poles, ro, tag):
    p = os.path.join(OUT, f"{tag}_n{nmc}.npz")
    if os.path.exists(p): z = np.load(p); return z["dev"], z["lev"], z["x"]
    dev, lev, xs = [], [], []
    for v, cin in draws(nmc):
        f, h = resp(v, gbw, poles, ro, cin); dev.append(bands(f, h) - BN); lev.append(lvl(f, h) - LN)
        xs.append([v[k] / NOM[k] - 1 for k in NODES] + [cin / 10e-12 - 1])
    dev, lev, xs = np.array(dev), np.array(lev), np.array(xs); np.savez(p, dev=dev, lev=lev, x=xs, fc=FC); return dev, lev, xs
rngb = np.random.default_rng(90)
def boot(dev, lev):
    d = np.abs(dev); n = len(d); p95 = np.percentile(d, 95, axis=0); b16, bw = [], []
    for _ in range(3000):
        q = np.percentile(d[rngb.integers(0, n, n)], 95, axis=0); b16.append(q[I16]); bw.append(q[M16].max())
    return dict(n=n, p16=float(p95[I16]), ci16=[float(x) for x in np.percentile(b16, [5, 95])], pw=float(p95[M16].max()),
                fw=float(FC[M16][np.argmax(p95[M16])]), ciw=[float(x) for x in np.percentile(bw, [5, 95])],
                lvl=float(np.percentile(np.abs(lev), 95)), band=[float(x) for x in p95])
def verdict(b):
    lo, hi = b["ciw"]
    if hi <= 0.5 and b["lvl"] <= 0.5: return "PASS"
    if lo > 0.5: return "FAIL"
    return "LIMIT" if (hi - lo) / 2 < 0.005 else "OPEN"
res = dict(nominal=dict(gbw=8e6, poles=H, ro=1.0, cin=10e-12, parts=NOM), tol=TOL, window=WIN, fc=FC.tolist(), corners={})
print("nominal: 8 MHz, H, Ro 1 ohm, Cin 10 pF, parts " + json.dumps({k: float(f"{v:.4g}") for k, v in NOM.items()}), flush=True)
for (rd, poles), ro in [(c, r) for c in (("H", H), ("H23", H23)) for r in (0.2, 3.0)]:
    f2, h2 = resp(NOM, 2e6, poles, ro, 10e-12); alone = bands(f2, h2) - BN
    for nmc in (400, 2000, 8000):
        dev, lev, _ = run(nmc, 2e6, poles, ro, f"{rd}_ro{ro:g}"); b = boot(dev, lev); b["verdict"] = verdict(b)
        if b["verdict"] != "OPEN": break
    b["chip_alone"] = [float(x) for x in alone]
    res["corners"][f"{rd} Ro {ro:g}"] = b
    print(f"  {rd:3s} Ro {ro:g}: 16k p95 {b['p16']:.3f} CI {b['ci16'][0]:.3f}-{b['ci16'][1]:.3f}; worst band {b['pw']:.3f} at {b['fw']:.0f} Hz "
          f"CI {b['ciw'][0]:.3f}-{b['ciw'][1]:.3f}; level {b['lvl']:.3f}; n {b['n']}: {b['verdict']} | the 2 MHz chip alone, worst band <= 16 kHz "
          f"{np.abs(alone[M16]).max():.3f} dB", flush=True)
    json.dump(res, open(os.path.join(OUT, "outyard.json"), "w"), indent=1)
dev, lev, xs = run(400, 8e6, H, 1.0, "typical")
d = np.abs(dev); p95 = np.percentile(d, 95, axis=0); w = int(np.argmax(p95[M16])); hi = FC >= 4.9e3
names = list(NODES) + ["CIN"]; cor = [abs(np.corrcoef(xs[:, j], dev[:, w])[0, 1]) if np.std(xs[:, j]) > 0 else 0 for j in range(len(names))]
cause = sorted(zip(cor, names), reverse=True)[:3]
res["typical"] = dict(n=len(d), p95_5k_20k=float(p95[hi].max()), worst_band=float(p95[M16].max()), worst_f=float(FC[M16][w]),
                      cause=[(n, round(float(c), 3)) for c, n in cause], lvl=float(np.percentile(np.abs(lev), 95)), band=[float(x) for x in p95])
t = res["typical"]
print(f"  typical build (8 MHz, H, Ro 1; 400 units): 5-20 kHz p95 {t['p95_5k_20k']:.3f} dB; worst band {t['worst_band']:.3f} dB at {t['worst_f']:.0f} Hz "
      f"(most correlated: " + ", ".join(f"{n} {c:.2f}" for n, c in t["cause"]) + f"); level p95 {t['lvl']:.3f} dB", flush=True)
vs = [c["verdict"] for c in res["corners"].values()]
res["verdict"] = "FAIL" if "FAIL" in vs else ("LIMIT" if "LIMIT" in vs else ("PASS" if all(v == "PASS" for v in vs) else "OPEN"))
json.dump(res, open(os.path.join(OUT, "outyard.json"), "w"), indent=1)
print(f"output stage yardstick: {res['verdict']}", flush=True)
