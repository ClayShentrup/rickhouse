"""Regulator headroom (SPDX-License-Identifier: AGPL-3.0-or-later), 2026-12-09.
The +22 V JFET rail's LT3014B LDO runs from its own charge-pump doubler tap on the secondary (design.JTAP); the +-15 V op-amp rails'
LM317 / LM337 from the 10 mF reservoirs. At the greatest load (Sag 0, Master 10, Gain / Treble /
Bass 10, Shade 0) on the hardest DIs (the published lead DI, plus RH_DI_HEAVY if set), each regulator's input at its lowest
instant (the ripple trough, from the 48 kHz waveform) must clear its output + its dropout + 1 V: TI specifies the LM317 / LM337 for
3 V <= VI - VO; the LT3014B's dropout is 0.35 V at 20 mA typical (0.6 V taken, the guaranteed curve's top; its load is ~1 mA), plus
the 100 ohm filter's 0.11 V after it. Mains at nominal and -10 %
(the transformer's open-circuit voltage scaled). At +10 % mains, idle (no signal), every regulator's input at its highest must stay
under its maximum: 80 V for the LT3014B, 40 V input-output for the LM317 / LM337. The regulators' input currents are design
the netlist's own (netlist.reg_draw(), from the ideal-rail operating point since 2026-12-17; IREGJ / IREGP / IREGN); each run reports
what the ideal rails delivered against them (within 10 %: they rise 4-7 % while playing hard, millivolts at the reservoirs). Writes work/regulators.json.
    regulators.py [--no-tap]     (--no-tap: the +22 V LDO on C_RES+ instead, the circuit before 2026-12-09's tap, for the record)
Record (2026-12-09): on C_RES+ the trough at -10 % mains was 22.25 V; a plain diode-capacitor tap on the same winding 22.30 V
(the dip is the winding's sag under the power amp's load, which a same-winding peak detector shares): both FAIL."""
import sys, os, json, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE)); sys.path.insert(0, os.path.join(ROOT, "tools")); sys.path.insert(0, os.path.dirname(HERE))
import tran, di, paths, design as D, netlist as N
DROP_LDO, DROP_317 = 0.6 + D.VJ_RC[0] * 1.1e-3, 3.0; MARGIN = 1.0; VMAX_LDO, VMAX_317 = 80.0, 40.0
TAP = "--no-tap" not in sys.argv
if not TAP: D.JTAP = None
VAC0 = D.XFMR["vac"]
def stim():
    x = di.load_di(paths.di_file(paths.PUZZLE), 17.4, 3.6) * 1.6 * 2.0
    out = [("the puzzle lead DI +6 dB", x)]
    hv = os.environ.get("RH_DI_HEAVY")   # optional: a second, heavier DI (a WAV path; calibrated like the first, x RH_DI_SCALE)
    if hv:
        y = di.load_di(hv) * float(os.environ.get("RH_DI_SCALE", "1.0")); n = 4 * 48000
        c = np.concatenate([[0], np.cumsum(y ** 2)]); st = np.arange(0, len(y) - n, 24000); s0 = int(st[np.argmax(c[st + n] - c[st])])
        out.append(("RH_DI_HEAVY, loudest 4 s, +6 dB", y[s0:s0 + n] * 2.0))
    return out
def run(x, mains, kn):
    D.XFMR["vac"] = VAC0 * mains
    x = x.copy(); x[:4800] *= np.linspace(0, 1, min(4800, len(x))); emf = di.emf_from_jack(np.concatenate([np.zeros(19200), x]))
    pj = ("vjr",) if TAP else ()
    r = tran.run_segment(emf, kn, probes=("vpr", "vnr", "vps", "vns", "po") + pj, currents=("VJ", "VP15", "VN15"), tag="reg", nice=10, keep=True)
    import shutil
    if len(r["vpr"]) < len(emf) or not np.isfinite(r["vpr"]).all(): raise RuntimeError(f"ngspice stopped early: see {r['_dir']}")
    shutil.rmtree(r["_dir"], ignore_errors=True)
    k0 = int(0.35 * 48000); k1 = len(emf) - int(0.05 * 48000)   # (the 48 kHz decimator's edge rings over the last samples: 64.2 V at the
    g = {k: v[k0:k1] for k, v in r.items() if isinstance(v, np.ndarray)}   # doubler where it sat at 59.3 V; trimmed 2026-12-09)
    g["vj_in"] = g["vjr"] if TAP else g["vpr"]; return g
res = []; HOT = {"gain": 10, "treble": 10, "bass": 10, "master": 10, "sag": 0, "shade": 0, "clip": 0}
for mains in (1.0, 0.9):
    for nm, x in stim():
        g = run(x, mains, HOT); rd = N.reg_draw()
        row = dict(test="low", mains=mains, stimulus=nm, ldo_on=("JTAP" if TAP else "C_RES+"),
                   ldo_in_trough=round(float(g["vj_in"].min()), 3), vpr_trough=round(float(g["vpr"].min()), 3), vnr_trough_abs=round(float(-g["vnr"].max()), 3),
                   vps_min=round(float(g["vps"].min()), 2))
        row["headroom_vj"] = round(row["ldo_in_trough"] - D.VJ, 3); row["headroom_p15"] = round(row["vpr_trough"] - D.VOP, 3); row["headroom_n15"] = round(row["vnr_trough_abs"] - D.VOP, 3)
        ij, ip, i_n = -float(g["i:VJ"].mean()), -float(g["i:VP15"].mean()), float(g["i:VN15"].mean())
        row["draw_vs_design"] = [round(ij / rd["j"], 3), round(ip / rd["p"], 3), round(i_n / rd["n"], 3)]
        row["need"] = dict(vj=DROP_LDO + MARGIN, pm15=DROP_317 + MARGIN)
        row["ok"] = row["headroom_vj"] >= DROP_LDO + MARGIN and min(row["headroom_p15"], row["headroom_n15"]) >= DROP_317 + MARGIN and all(abs(v - 1) <= 0.10 for v in row["draw_vs_design"])
        res.append(row); print(json.dumps(row), flush=True)
g = run(np.zeros(int(2.4 * 48000)), 1.1, dict(HOT, master=0, gain=0))   # (the doubler, cold-started, levels off by ~1.5 s)
row = dict(test="high", mains=1.1, stimulus="idle", ldo_in_max=round(float(g["vj_in"].max()), 3), vpr_max=round(float(g["vpr"].max()), 3), vnr_max_abs=round(float(-g["vnr"].min()), 3))
row["ok"] = row["ldo_in_max"] <= VMAX_LDO and max(row["vpr_max"] - D.VOP, row["vnr_max_abs"] - D.VOP) <= VMAX_317
res.append(row); print(json.dumps(row), flush=True)
json.dump(res, open(os.path.join(ROOT, "work", "regulators" + ("" if TAP else "_notap") + ".json"), "w"), indent=1)
print("PASS" if all(r["ok"] for r in res) else "FAIL", f"(trough >= output + dropout + {MARGIN:g} V at nominal and -10 % mains; maxima at +10 % idle)")
