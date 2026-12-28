"""The speaker's DC protection (SPDX-License-Identifier: AGPL-3.0-or-later), 2026-12-10: design.DC_PROTECT in the whole netlist, the
family's speaker switch (spice/speaker_switch.py: two IRLB4030 back to back floated by a VOM1271, SMBJ33CA across them) between the
LM3886's output node and the speaker, after the Zobel and the feedback take-off; the sense resistor stays in the speaker's return.
The switch is closed while its gates are above 4.5 V and open below 1.0 V (VGS, the block's own criteria).
Every run starts cold with the real supply and the mute hold (verify/power_cycle.py's harness), mains on throughout.
  fault +/-: a shorted output device (0.05 ohm from the LM3886's output to its + or - rail) at 6.0 s, the switch closed by then;
             trip time = from the fault until VGS < 1.0 V. Pass: <= 200 ms. At Sag 10 and at Sag 0 (the stiffest rail: the largest
             DC the switch must break, reported as the speaker current as it opens, with the switch's peak voltage after it).
  no chatter: from 5.0 s, after the switch has closed, a 40 Hz sine at full power (the input driven 10 dB past clipping), 3.5 s.
             Pass: VGS never falls below 4.5 V; the margin is the detector's largest excursion each way against where it trips.
             The low E and E chord at all-10 + Sag 10 stall this harness; their chatter check is dc_detect.py --chatter.
Knobs for every case: Gain / Master / Treble / Bass / Sag 10, Shade 0, Clip 0, Reverb 0 (the hottest the speaker gets).

    dc_protect.py                                      (writes work/dc_protect.json)"""
import sys, os, json, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(ROOT, "tools")); sys.path.insert(0, os.path.dirname(HERE)); sys.path.insert(0, HERE)
import tran, slot, design as D, power as PW
SR = 16000; KN = {"gain": 10, "master": 10, "treble": 10, "bass": 10, "sag": 10, "shade": 0, "clip": 0, "reverb": 0}
P = D.DC_PROTECT; T_FAULT = 6.0; T_SIG = 5.0
PROBES = ("po", "sk", "pox", "pdf", "pdb", "xspk.g", "xspk.s")
import power_cycle as PC
PC.EVENTS = [("power-on", 0.025, None), ("(never off)", 1e3, None)]

# (2026-12-23) the solver sets by name (tools/tran.py SOLVERS), passed to the run and not through RH_TRAN_OPTS, which made every figure a study
def run(emf, fault=None, tag="dcp", kn=None):
    # the step cap: 5.2 us (the 48 kHz renders' step). First the switch block's own verifier options (trapezoidal, reltol 1e-4,
    # abstol 1e-10: gear maxord=2 stalls at the VOM1271's W1 as the switch opens, as in dc_detect.py), then the house options at
    # 4.3 us, then reltol 1e-3 (the case records which ran)
    # (2026-12-10) First Hanwell's whole-amp switch options ("gear": gear with gmin 1e-10, rshunt 1e12, a 2 us step cap): the only set
    # that stepped through the full-length power-up + fault run here (the house options and the trapezoidal sets stall where the
    # VOM1271's sense switch W1 turns on, 0.148 s into power-up, or near 2.76 s). Then the others as fallbacks.
    # (2026-12-16) With the output coil in, every set stalls where the VOM1271's W1 turns on (0.148 s); the second try is Hanwell's set
    # with the block's opt-in smooth W1 / S1 (design.DC_PROTECT reads RH_SWSMOOTH). Without the coil, on the reference card, the
    # +rail fault trips in 95.0 ms; with the coil on the smooth card in 94.6 ms (work/inblock/run_dcp_iso.log).
    tries = [(2.0, "gear", False), (2.0, "gear", True), (5.2, None, False), (5.2, "tight", False), (5.2, "block", False), (4.3, None, False),
             (5.2, "loose", False)]   # (step cap us, solver set, the block's smooth W1 / S1)
    # (2026-12-16) With the coil in (design.PA_OUT), the reference-card try has stalled at W1 in every run so far, each one costing
    # tens of minutes before the retry: the smooth try goes first there. Without the coil the reference card stays first.
    # The -rail Sag 0 fault (the stiffest rail, the largest break) stalled on every set at 2 us and up, 26.6 ms after the fault: the
    # switch opening on the coil's current (that case tripped at 27.1 ms before the coil). Finer step caps on the smooth set come next.
    if D.PA_OUT: tries = [tries[1], (1.0, "gear", True), (0.5, "gear", True), tries[0]] + tries[2:]
    for n, (tmax, solver, smooth) in enumerate(tries):
        how = f"tmax {tmax} us, {solver or 'house'} set" + (", the block's smooth W1 / S1" if smooth else "")
        try:
            with slot.spice_slot():
                r = tran.run_segment(emf, kn or KN, sr=SR, os_rate=4, probes=PROBES, currents=("VLED", "VISPK"), tag=tag, nice=10, solver=solver,
                                     build=PW.build, build_kw=dict(envelope=PC.envelope(), smooth=smooth, fault=(fault, T_FAULT) if fault else None), keep=True, tmax_us=tmax, points="solver")
            r["_solver"] = how; r["vgs"] = r["xspk.g"] - r["xspk.s"]; return r
        except RuntimeError as e:
            if n == len(tries) - 1 or "stopped early" not in str(e): raise
            print(f"  (stalled at {how}; retrying)", flush=True)

def break_measures(r, t_fault=T_FAULT):
    """the break, read on every time point the solver took (run_segment(points="solver"), 2026-12-24; on an interpolated 64 kHz grid the spike read up to 1 V low).
    Peaks after the switch starts to open (VGS < vgs_on): across the switch, drain to drain (where the SMBJ33CA sits), and each side to ground (po: the LM3886's output; pox: the speaker's
    hot end)."""
    c = r["_raw"]; t = c["_t"]
    v = c["xspk.g"] - c["xspk.s"]; j0 = int(np.searchsorted(t, t_fault)); jo = j0 + int(np.argmax(v[j0:] < P["vgs_on"]))
    w = slice(int(np.searchsorted(t, t[jo] - 0.02)), jo); sw = np.abs(c["po"] - c["pox"])
    return {"break_current_a": round(float(np.max(np.abs(c["i:VISPK"][w]))), 2), "break_voltage_v": round(float(np.max(np.abs(c["po"][w]))), 2),
            "switch_peak_v_after": round(float(np.max(sw[jo:])), 1), "switch_peak_at_s": round(float(t[jo + int(np.argmax(sw[jo:]))]), 6),
            "po_peak_v_after": round(float(np.max(np.abs(c["po"][jo:]))), 1), "pox_peak_v_after": round(float(np.max(np.abs(c["pox"][jo:]))), 1),
            "break_grid": "the solver's points"}

def closed_at(vgs):
    k = np.argmax(vgs > P["vgs_on"]); return round(k / SR, 3) if vgs[k] > P["vgs_on"] else None

if __name__ == "__main__":
    out = {"knobs": KN, "design": P["desc"], "cases": {}}; J = os.path.join(ROOT, "work", "dc_protect.json")
    for nm, sgn, kn in (("fault +rail", 1, KN), ("fault -rail", -1, KN), ("fault +rail, Sag 0", 1, dict(KN, sag=0)),
                        ("fault -rail, Sag 0", -1, dict(KN, sag=0))):
        r = run(np.zeros(int((T_FAULT + 0.6) * SR)), fault=sgn, tag="dcpf", kn=kn); v = r["vgs"]; k0 = int(T_FAULT * SR)
        kt = k0 + np.argmax(v[k0:] < P["vgs_off"]); ok = bool(v[kt] < P["vgs_off"])
        ko = k0 + np.argmax(v[k0:] < P["vgs_on"])   # (the switch starting to open)
        spk = r["pox"] - r["sk"]
        out["cases"][nm] = {"switch_closed_at_s": closed_at(v), "trip_ms": round((kt - k0) / SR * 1e3, 1) if ok else None,
                            "detector_v_at_trip": round(float(r["pdf"][kt]), 3),
                            **break_measures(r),
                            "speaker_v_100ms_after": round(float(np.max(np.abs(spk[kt + int(0.1 * SR):]))), 3) if ok else None,
                            "solver": r["_solver"], "stamp": r["_stamp"], "pass": bool(ok and (kt - k0) / SR <= 0.2)}
        print(nm, out["cases"][nm], flush=True); json.dump(out, open(J, "w"), indent=1)
    t = np.arange(int(3.5 * SR)) / SR; sine = 1.0 * np.sin(2 * np.pi * 40 * t)      # (1 V of pickup EMF at Gain 10: far past clipping)
    for nm, sig in (("40 Hz full power", sine),):
        emf = np.concatenate([np.zeros(int(T_SIG * SR)), sig]); r = run(emf, tag="dcpc"); v = r["vgs"]; k0 = int(T_SIG * SR)
        y = r["pox"] - r["sk"]
        out["cases"][nm] = {"switch_closed_at_s": closed_at(v), "speaker_peak_v": round(float(np.max(np.abs(y[k0:]))), 2),
                            "detector_max_v": round(float(np.max(r["pdf"][k0:])), 3), "detector_min_v": round(float(np.min(r["pdf"][k0:])), 3),
                            "vgs_min_v": round(float(np.min(v[k0:])), 2), "solver": r["_solver"], "stamp": r["_stamp"], "pass": bool(np.min(v[k0:]) > P["vgs_on"])}
        print(nm, out["cases"][nm], flush=True); json.dump(out, open(J, "w"), indent=1)
