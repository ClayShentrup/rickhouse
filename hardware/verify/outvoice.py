"""(2026-12-16) the output L || R with its correction: the voice rows. Run twice: RH_PAOUT=off (today) and on (the change), both with
RH_PAHP=staged; then report. Rows: the response into the amp's own speaker (Jensen C12N model), into a plain 8 ohm resistor, and into
another speaker model (Eminence Legend 1258: Re 7.44, fs 94 Hz, Qms 6.15, Qes 1.18, Le 0.70 mH, Eminence's product page; its Le split as
design.speaker_network's, scaled), each at GBW 8 and 2 MHz; and the output impedance at the jack.
KEPT CHECK (2026-12-16, the design review; moved from the work area 2026-12-16), with outlr.py final and outwin2.py: rerun when anything
between the infrasonic stage and the jack changes.
    RH_PAOUT=off python hardware/verify/outvoice.py save today     (the circuit without the coil and its correction)
    python hardware/verify/outvoice.py save final                  (the tree's circuit: RH_PAOUT and RH_PAHP at their defaults)
    python hardware/verify/outvoice.py report                      (any argument but save: final against today)
Writes / reads work/verify_kept/outvoice/outvoice_<TAG>.npz."""
import sys, os, math, re, numpy as np
import kept_common as KC
from kept_common import D, N, S, K
import outlr as O
OUT = os.path.join(KC.OUT_ROOT, "outvoice")
F = np.geomspace(62, 10000, 40); FV = (62, 125, 250, 500, 1000, 2000, 4000, 8000, 10000)
def legend(t):
    Re, fs, Qms, Qes, Le = 7.44, 94.0, 6.15, 1.18, 0.70e-3; w = 2 * math.pi * fs
    cm = Qes / (w * Re); lc = 1 / (w * w * cm); res = Re * Qms / Qes; k = Le / 0.9e-3
    for nm, v in (("RSRE", Re), ("LSL1", 0.5e-3 * k), ("LSL2", 1.0e-3 * k), ("RSES", res), ("LSES", lc), ("CSES", cm)):
        t = N.swap(t, rf"^({nm} \S+ \S+) \S+", rf"\g<1> {v:.6g}")
    return t
def resp(load, gbw):
    jk = "spj" if D.PA_OUT else "spa"
    t = O.net({}, "8R" if load == "8R" else "speaker", None, gbw)
    if load == "legend": t = legend(t)
    t += f"\n.ac dec 100 20 20k\n.control\nrun\nwrdata @D@/r.txt mag(v({jk})-v(sk))\n.endc\n.end\n"
    with K.spice_slot(n=3): d, o = S.run(t, "ov")
    f, (h,) = S.wr(d + "/r.txt", 1); return np.interp(F, f, 20 * np.log10(h))
if sys.argv[1] == "save":
    r = {}
    for gbw in (8e6, 2e6):
        for load in ("own", "8R", "legend"): r[f"{load}_{gbw:g}"] = resp(load, gbw)
        r[f"z_{gbw:g}"] = O.voice(None, gbw)[1]
    os.makedirs(OUT, exist_ok=True); np.savez(os.path.join(OUT, f"outvoice_{sys.argv[2]}.npz"), **r); print("saved", sys.argv[2])
else:
    a, b = np.load(os.path.join(OUT, "outvoice_today.npz")), np.load(os.path.join(OUT, "outvoice_final.npz"))
    k = [int(np.argmin(abs(F - x))) for x in FV]
    print("frequencies (Hz)          " + " ".join(f"{x:>7g}" for x in FV) + " | max |diff| 62 Hz-10 kHz")
    for load in ("own", "8R", "legend"):
        for g in ("8e+06", "2e+06"):
            d = b[f"{load}_{g}"] - a[f"{load}_{g}"]
            print(f"{load:7s} GBW {g:6s} change dB " + " ".join(f"{d[i]:+7.3f}" for i in k) + f" | {np.abs(d).max():.3f}")
    d = a["own_2e+06"] - a["own_8e+06"]; print(f"today:  2 MHz vs 8 MHz dB " + " ".join(f"{d[i]:+7.3f}" for i in k) + f" | {np.abs(d).max():.3f}")
    d = b["own_2e+06"] - b["own_8e+06"]; print(f"final:  2 MHz vs 8 MHz dB " + " ".join(f"{d[i]:+7.3f}" for i in k) + f" | {np.abs(d).max():.3f}")
    for nm, z in (("today 8 MHz", a["z_8e+06"]), ("final 8 MHz", b["z_8e+06"]), ("today 2 MHz", a["z_2e+06"]), ("final 2 MHz", b["z_2e+06"])):
        print(f"Zout at the jack, {nm:12s} " + " ".join(f"{x:7.2f}" for x in z) + " ohm")
