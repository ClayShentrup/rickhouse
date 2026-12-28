"""The LM3886 on real playing at 90 % mains (SPDX-License-Identifier: AGPL-3.0-or-later). KEPT CHECK (2026-12-16, the design review;
moved from the work area 2026-12-16): rerun when anything between Q4 and the speaker changes.
(2026-12-15, the design review's question from UH-20) is the LM3886 a clipper on real playing, and does the infrasonic stage add to it?
A high-pass after the last clipper tilts the clipped flat tops and raises the peak the power chip is asked for.

Runs (the tree's circuit: Q2's follower (the work area's F55, now the design), CJO 220 nF, the jack 1.82M / 47 pF, and no output coil
unless RH_PAOUT=on (the stage's own change, as when the check was made); the real transformer supply at 90 % mains):
  stage   none (CO4 into RIN4, RPAI 1k) | sk (the 30 Hz Sallen-Key, 270n / 470n / 7.68k, OPA1642, RPAI 20k / CPAI 68 pF)
  ctx     hot (Gain / Master / Treble / Bass / Clip 10, Sag / Shade / Reverb 0) | g10m1 (Gain 10, Master 1, the tone controls at their defaults, Clip 0)
  level   0 (natural) | 12 (+12 dB)
Stimulus: kept_common.stim_short's five picks (E4 medium, A2 hard, D3 hard, E4 hard, E5 chord hard), then a held low E (E2, picked hard, 2.5 s) and a
held low A power chord (A2, its just fifth and octave, 2.5 s), each then 0.5 s of silence (amp_sanity's Karplus-Strong strings).
Probes: po, sk, pinp (the chip's + input, which does not depend on the chip: the macro's input draws no current), the rails at the chip
(vps, vns) and the macro's own unclamped output y and its swing limits t / b (xpa.x1.*).

Report, per segment:
  demand   the chip's peak output with open rails (+-60 V, the same stage driven by the real run's pinp) against the real limit there
  at limit the share of samples where the real chip is at its limit (y above t or below b: the soft clamp past its midpoint) and the
           count; the family's criterion is zero on the playing set at +12 dB and 90 % mains
  diff     the speaker (po - sk), the real rails less open rails (the same small power-stage netlist, both driven by the run's pinp; the
           real case also by the run's own rails, so the difference is the clipping alone), rms and peak, dB re the open-rail signal
    python hardware/verify/powerclip.py run STAGE CTX LEVEL     (STAGE: none | sk; CTX: hot | g10m1; LEVEL: 0 | 12)
    python hardware/verify/powerclip.py report
Writes work/verify_kept/powerclip/<STAGE>_<CTX>_L<LEVEL>.npz (and the report's small-netlist cache <...>_small.npz beside it).
The recorded + input for shortbench.py's rec: loads is sk_hot_L12.npz there."""
import sys, os, subprocess, tempfile, shutil, numpy as np
STAGE = sys.argv[2] if len(sys.argv) > 3 and sys.argv[1] == "run" else None
if STAGE == "sk": os.environ["RH_PAHP"] = "2.7e-7,4.7e-7,7680"; os.environ["RH_PAI"] = "20000,6.8e-11"
elif STAGE == "none": os.environ["RH_PAHP"] = "off"; os.environ.pop("RH_PAI", None)
if STAGE: os.environ.setdefault("RH_PAOUT", "off")   # (2026-12-16) the stage's own change, without the output coil (RH_PAOUT=on to add it)
import kept_common as KC
from kept_common import D, N, K
import tran, ngcheck, paths
from scipy.signal import resample_poly
sys.path.insert(0, paths.suite_dir())
import amp_sanity as A
OUT = os.path.join(KC.OUT_ROOT, "powerclip"); SR = K.SR; MAINS = 0.9
CTX = {"hot": dict(KC.KN), "g10m1": dict(KC.KN, gain=10.0, master=1.0, treble=D.DEFAULTS["treble"], bass=D.DEFAULTS["bass"], clip=0.0)}
INT = ("xpa.x1.y", "xpa.x1.t", "xpa.x1.b")
SEGS = list(KC.PICKS) + ["held low E", "held low A chord"]
def stim():
    x, ons = KC.stim_short(); x = x[:-int(0.2 * SR)]
    e = A.pluck(SR / 582, 2.5, 0.5, np.random.default_rng(6))
    ch = sum(A.pluck(SR / n, 2.5, 0.45, np.random.default_rng(5 + k)) for k, n in enumerate((873, 582, 436)))   # A2, E3 (3:2), A3
    ons = list(ons); pos = len(x)
    parts = [x]
    for s in (e, ch):
        ons.append(pos); parts += [s, np.zeros(SR // 2)]; pos += len(s) + SR // 2
    return np.concatenate(parts + [np.zeros(int(0.2 * SR))]), ons
def run(stage, ctx, lv):
    os.makedirs(OUT, exist_ok=True); f = f"{OUT}/{stage}_{ctx}_L{lv}.npz"
    if os.path.exists(f): return
    D.XFMR = dict(D.XFMR, vac=D.XFMR["vac"] * MAINS)
    x, ons = stim(); e = x * 10 ** (lv / 20) * K.VFS
    with K.spice_slot(n=3, low=False):
        r = tran.run_segment(e, CTX[ctx], probes=("po", "sk", "pinp", "vps", "vns") + INT, tag=f"pclip_{stage}{ctx}{lv}")   # (no edit: the tree's Q2 follower is the work area's F55)
    np.savez(f, **{k.replace(".", "_"): v for k, v in r.items() if not k.startswith("_")}, ons=np.array(ons), names=np.array(SEGS), secs=r["_secs"])
    print(stage, ctx, lv, f"{r['_secs']:.0f} s", flush=True)
STAGE_EL = ("XPA", "RPF", "RPG", "CPG", "RZ", "CZ", "VISPK", "RSRE", "LSL1", "LSL2", "RSL2", "RSES", "LSES", "CSES", "RSNS")
# (2026-12-16, on moving here) the output coil (design.PA_OUT, on by default since the staged circuit was applied) sits between VISPK's
# node and the speaker: its three elements go into the small netlist with the rest, or the speaker would hang from an unconnected node
if getattr(D, "PA_OUT", None): STAGE_EL += ("LOUT", "RLDC", "ROUT")
def small(z, rails, os_rate=4):
    """the power stage and speaker alone, + input from the run's pinp; rails 'real' (the run's vps / vns) or 'open' (+-60 V)"""
    t = N.build(dict(KC.KN), source="pickup", supply="xfmr")
    keep = [l for l in t.splitlines() if l.startswith((".include", ".lib", ".model", ".param", ".func"))]
    el = [l for l in t.splitlines() if l.split()[:1] and l.split()[0] in STAGE_EL]
    assert len(el) == len(STAGE_EL), [l.split()[0] for l in el]
    el = N.swap(el, "^XPA pinp pn po vps vns LM3886", "XPA pinp pn po vpx vnx LM3886")
    d = tempfile.mkdtemp(prefix="pclip_small_")
    def src(nm, node, y):
        p = f"{d}/{nm}.txt"; yy = resample_poly(y, os_rate, 1); yy = np.r_[yy, np.full(3, yy[-1])]; tt = np.arange(len(yy)) / (SR * os_rate)   # (2026-12-16: held past the stop)
        np.savetxt(p, np.column_stack([tt, yy]), fmt="%.17g")
        return (f"A{nm} %v([{node}]) m{nm}\n.model m{nm} filesource (file=\"{p}\" amploffset=[0] amplscale=[1] timeoffset=0 "
                f"timescale=1 timerelative=false amplstep=false)")
    lines = keep + el + [src("pin", "pinp", z["pinp"])]
    if rails == "real": lines += [src("vp", "vpx", z["vps"]), src("vn", "vnx", z["vns"])]
    else: lines += ["VPX vpx 0 DC 60", "VNX vnx 0 DC -60"]
    T = len(z["po"]) / SR; step = 1 / (SR * os_rate)
    lines += [".options interp method=gear maxord=2 reltol=5e-4 abstol=1e-9 vntol=2e-6 itl4=40", ".save v(po) v(sk)",
              f".tran {step:.17g} {T:.17g} 0 {step:.17g}", ".control", "set filetype=binary", "run", f"wrdata {d}/out.txt v(po) v(sk)", ".endc", ".end"]
    open(f"{d}/x.cir", "w").write("small power stage\n" + "\n".join(lines) + "\n")
    p = subprocess.run(["nice", "-n", str(max(0, 10 - os.nice(0))), "ngspice", "-b", "x.cir"], cwd=d, capture_output=True, text=True)
    ngcheck.check(open(f"{d}/x.cir").read(), p, tag="pclip_small", cwd=d)   # (2026-12-16: exit 0, at the .tran stop, live)
    a = np.loadtxt(f"{d}/out.txt"); shutil.rmtree(d, ignore_errors=True)
    po = resample_poly(a[:, 1], 1, os_rate)[: len(z["po"])]; sk = resample_poly(a[:, 3], 1, os_rate)[: len(z["po"])]
    return po, sk
def db(a, b): return 20 * np.log10((a + 1e-12) / (b + 1e-12))
def report():
    print(f"the LM3886 on real playing: real transformer supply at {MAINS * 100:.0f} % mains; open rails = +-60 V (the same stage, same + input)")
    for stage in ("none", "sk"):
        for ctx in CTX:
            for lv in (0, 12):
                f = f"{OUT}/{stage}_{ctx}_L{lv}.npz"
                if not os.path.exists(f): print(f"== {stage} {ctx} L{lv}: not run"); continue
                z = np.load(f); ons = list(z["ons"]) + [len(z["po"])]
                cache = f"{OUT}/{stage}_{ctx}_L{lv}_small.npz"
                if os.path.exists(cache): c = dict(np.load(cache))
                else:
                    with K.spice_slot(n=3, low=False): (pr, sr_), (pq, sq) = small(z, "real"), small(z, "open")
                    c = dict(po_real=pr, sk_real=sr_, po_open=pq, sk_open=sq); np.savez(cache, **c)
                yr, yo = c["po_real"] - c["sk_real"], c["po_open"] - c["sk_open"]
                spk = z["po"] - z["sk"]; y, t, b = z["xpa_x1_y"], z["xpa_x1_t"], z["xpa_x1_b"]
                chk = np.sqrt(np.mean((yr - spk) ** 2)) / np.sqrt(np.mean(spk ** 2))
                print(f"== stage {stage}, {ctx}, {'+12 dB' if lv else 'natural'}: (small-netlist check, real rails against the full run: {20 * np.log10(chk + 1e-12):.0f} dB)")
                tot = 0
                for k, nm in enumerate(SEGS):
                    a_, b_ = int(ons[k]) - int(0.05 * SR), int(ons[k + 1]) - int(0.02 * SR)
                    sl = slice(a_, b_)
                    lim_hi, lim_lo = t[sl], b[sl]
                    dem = np.abs(c["po_open"][sl]).max(); head = min(lim_hi.min(), -lim_lo.max())
                    at = (y[sl] > t[sl]) | (y[sl] < b[sl]); n_at = int(at.sum()); tot += n_at
                    dif = yr[sl] - yo[sl]; ro = np.sqrt(np.mean(yo[sl] ** 2))
                    print(f"   {nm:17s} demand {dem:5.1f} V (open-rail peak at the chip's output) vs its limit {head:4.1f} V | at limit {100 * n_at / (b_ - a_):5.2f} % ({n_at} samples)"
                          f" | real - open: rms {db(np.sqrt(np.mean(dif ** 2)), ro):+6.1f} dB, peak {db(np.abs(dif).max(), np.abs(yo[sl]).max()):+6.1f} dB re open")
                print(f"   samples at the limit over the set: {tot}")
if __name__ == "__main__":
    if sys.argv[1] == "run": run(sys.argv[2], sys.argv[3], int(sys.argv[4]))
    else: report()
