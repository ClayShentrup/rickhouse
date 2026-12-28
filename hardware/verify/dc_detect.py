"""The speaker protection alone (SPDX-License-Identifier: AGPL-3.0-or-later), 2026-12-10: design.DC_PROTECT (the family's speaker
switch, spice/speaker_switch.py, with this amp's detector and delay sinking its LED from C_RES+ through RLED), the speaker as its
6.05 ohm voice coil after the switch, C_RES+ held at its idle level (27.3 V nominal; 24.5 V at -10 % mains, 30.0 V at +10 %),
the amplifier's output as an ideal source. The switch is closed with VGS above 4.5 V, open below 1.0 V. Fast, so it covers what
the whole-amp check (dc_protect.py) can't afford:
  closing: VGS reaching 4.5 V after power-on (C_RES+ stepped up at 0).
  thresholds: the output DC (each polarity, ramped at 0.1 V/s from 0 V at 5 s) at which VGS falls below 1.0 V.
  trip times: steps of +-0.5 ... +-5 V, and the two rail shorts dc_protect.py sees (23.6 V at Sag 0, 9.7 V at Sag 10, its own
              measured voltages), from 5 s; trip = VGS below 1.0 V.
Each at the drivers' typical gain (the card, BF 350) and under the sheet's minimum (hFE 200 at 2 mA; BF 180), and at the three mains.
  --chatter: the protection driven with the speaker voltage of whole-amp SPICE renders (tools/tran.py, the full netlist, its own
             supply) of the hardest playing: a low E and an E chord at Gain / Master / Treble / Bass / Sag 10 (and Gain 10 + Bass 10),
             after the switch has closed; the detector's excursion against its trip points, and VGS against 4.5 V. (The
             whole-amp harness, dc_protect.py, stalls on these two signals 1.0-1.3 s into them at every step cap and solver setting
             tried; the detector's 33k load on the output is negligible, so this split is exact to that load.)

    dc_detect.py [--chatter]                              (writes work/dc_detect.json / work/dc_chatter.json)"""
import os, sys, json, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); sys.path.insert(0, os.path.dirname(HERE))
from spice import run as _run, wr, N
import design as D
def run(txt, tag, nice=10):
    import slot      # (at most two of this project's ngspice processes at once)
    with slot.spice_slot(): return _run(txt, tag, nice=nice)
P = D.DC_PROTECT; T0 = 5.0
VPR = {"nominal": 27.3, "-10 %": 24.5, "+10 %": 30.0}
RE = D.speaker_network()["Re"]

def net(vpr, amp, bf=None, tend=8.0, step=1e-3, tmax=1e-4):
    body = D.part_netlist(P, "ao", "spk", "0", "vpr") + f"RSPK spk 0 {RE:g}\nVP15 vp15 0 PWL(0 0 1m 15)\nVN15 vn15 0 PWL(0 0 1m -15)\nVSK sk 0 0\nRJ spj spk 0.04\n"
    if bf is not None:
        body = body.replace(" BC846B\n", " QBMIN\n") + D.PROT_MODELS.split("\n")[0].replace("BC846B", "QBMIN").replace("Bf=350", f"Bf={bf:g}") + "\n"
    return (f"* speaker protection alone\n.include {N.MODELS}\nVPRS vpr 0 PWL(0 0 1m {vpr:g})\n" + (f"VAO ao 0 {amp}\n" if amp is not None else "@SRC@")
            + body + f".options reltol=1e-4 abstol=1e-10\n.tran {step:.17g} {tend:.17g} 0 {tmax:.17g}\n.control\nrun\n"
            "wrdata @D@/o.txt v(xspk.g,xspk.s) v(pdf)\n.endc\n.end\n")

def sim(vpr, amp, bf=None, tend=8.0):
    d, out = run(net(vpr, amp, bf, tend), "dcd", nice=10)
    try: t, (vgs, pdf) = wr(d + "/o.txt", 2)
    except Exception: print(out[-3000:]); raise
    if t[-1] < tend * 0.999: print(out[-3000:]); raise RuntimeError(f"ngspice stopped at {t[-1]:.4f} s of {tend:g} s")
    return t, vgs, pdf

def closed_at(t, vgs):
    k = np.argmax(vgs > P["vgs_on"]); return round(float(t[k]), 3) if vgs[k] > P["vgs_on"] else None

def chatter():
    W = os.path.join(os.path.dirname(os.path.dirname(HERE)), "work"); J = os.path.join(W, "dc_chatter.json"); out = {"design": P["desc"], "cases": {}}
    PRE = 1.0   # (the switch closes ~0.15 s after the rail appears: the render starts once it is closed)
    for nm, f in (("low E, all 10 + Sag 10", "hot_note_drv16"), ("E chord, all 10 + Sag 10", "hot_chord_drv16"),
                  ("low E, Gain 10 + Bass 10", "g10b10_note_drv16"), ("E chord, Gain 10 + Bass 10", "g10b10_chord_drv16")):
        z = np.load(os.path.join(W, "postnote", f + ".npz")); sr = int(z["sr"]); po = z["po"]
        for mains, bf in (("nominal", None), ("-10 %", 180), ("+10 %", None)):
            fn = os.path.join(W, "dcd_chatter_po.txt"); poh = np.r_[po, np.full(3, po[-1])]; t = PRE + np.arange(len(poh)) / sr
            np.savetxt(fn, np.r_[[[0.0, po[0]]], np.c_[t, poh]], fmt="%.17g")   # (2026-12-16: 3 samples past the stop, held)
            tend = PRE + len(po) / sr
            txt = net(VPR[mains], None, bf, tend, step=1 / sr, tmax=1 / sr).replace("@SRC@", f"AAO %v([ao]) aosrc\n.model aosrc filesource (file=\"{fn}\" amploffset=[0] "
                                                                                     "amplscale=[1] timeoffset=0 timescale=1 timerelative=false amplstep=false)\n")
            d, o = run(txt, "dcc", nice=10)
            try: tt, (vgs, pdf) = wr(d + "/o.txt", 2)
            except Exception: print(o[-3000:]); raise
            if tt[-1] < tend * 0.999: print(o[-3000:]); raise RuntimeError(f"ngspice stopped at {tt[-1]:.4f} s of {tend:g} s")
            k = tt >= PRE; ok = closed_at(tt, vgs)
            row = {"switch_closed_at_s": ok, "po_peak_48k_samples_v": round(float(np.max(np.abs(po))), 2), "detector_max_v": round(float(pdf[k].max()), 3),
                   "detector_min_v": round(float(pdf[k].min()), 3), "vgs_min_v": round(float(vgs[k].min()), 2)}
            row["pass"] = bool(ok is not None and ok < PRE and row["vgs_min_v"] > P["vgs_on"])
            out["cases"][f"{nm}, {mains}, Bf {'typ' if bf is None else bf}"] = row
            print(nm, mains, bf, json.dumps(row), flush=True); json.dump(out, open(J, "w"), indent=1)

if __name__ == "__main__" and "--chatter" in sys.argv: chatter(); sys.exit(0)
if __name__ == "__main__":
    out = {"design": P["desc"], "cases": {}}
    J = os.path.join(os.path.dirname(os.path.dirname(HERE)), "work", "dc_detect.json")
    for mains, vpr in VPR.items():
        for bf in (None, 180):
            lab = f"{mains}, Bf {'typ' if bf is None else bf}"; row = {}
            t, v, _ = sim(vpr, "0", bf, 3.0); row["closes_s"] = closed_at(t, v); row["vgs_closed_v"] = round(float(v[-1]), 2)
            for sg in (1, -1):   # thresholds: a 0.1 V/s ramp from T0 (the 1.03 s filter lags it by ~0.1 V)
                t, v, pdf = sim(vpr, f"PWL(0 0 {T0} 0 {T0 + 60} {sg * 6})", bf, T0 + 60)
                k = np.flatnonzero((t > T0) & (v < P["vgs_off"])); row[f"threshold_{'+' if sg > 0 else '-'}_v"] = round(float(sg * 0.1 * (t[k[0]] - T0)), 2) if len(k) else None
                row[f"detector_at_trip_{'+' if sg > 0 else '-'}_v"] = round(float(pdf[k[0]]), 3) if len(k) else None
            trips = {}
            for lv in (0.5, 1, 1.5, 2, 3, 5, 9.7, 23.6):
                for sg in (1, -1):
                    t, v, _ = sim(vpr, f"PWL(0 0 {T0} 0 {T0 + 1e-4} {sg * lv})", bf, T0 + 6)
                    k = np.flatnonzero((t > T0) & (v < P["vgs_off"]))
                    trips[f"{sg * lv:+g} V"] = round(float(t[k[0]] - T0) * 1e3, 1) if len(k) else None
            row["trip_ms"] = trips; out["cases"][lab] = row
            print(lab, json.dumps(row), flush=True); json.dump(out, open(J, "w"), indent=1)
