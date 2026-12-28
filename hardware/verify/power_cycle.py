"""Power-on, power-off and mains dropout at the speaker, with the real supply (SPDX-License-Identifier: AGPL-3.0-or-later), 2026-12-09.
netlist.build(supply="xfmr", rails="real") from cold (every capacitor empty), with the mains switched by an envelope on the
transformer's secondary. Every supply follows its source as the real parts do, instead of the fixed sources the audio checks use:
  - the +-15 V regulators (LM317 / LM337): min(15 V, their reservoir - 2 V dropout), floored at 0; their input currents scale with
    their output (op-amp loads);
  - the +22 V LT3014B: min(its set point, the doubler tap - 0.35 V dropout), floored at 0; the tap's draw scales the same way;
  - the LM3886's under-voltage protection (data sheet: internal biasing is off while |V+| + |V-| <= 12 V, and V- must be at least
    -9 V at its pin to release it) and its mute pin (muted below 0.5 mA out of pin 8, which sits at V- + |V-| - 2.6 V, i.e. -2.6 V;
    RM = design.PA_MUTE's resistor to V-, through its optional hold network), both applied to the LM3886's input, as the part
    mutes the signal going into the amplifier; the part's own transition between muted and on (data-sheet Figure 44) is taken as
    a smooth step centered on 0.35 mA (about 0.2 to 0.5 mA).
The timeline (one run): mains on at a crest; 3 cycles out at 5 s; 300 ms out at 9 s; 2 s out at 14 s (the regulators drop out);
off at 22 s; read to 27 s (the power amp's rails at ~2 V). Guitar plugged
in, silent, at the given knobs. For each event, up to the next: the peak speaker voltage (v(po) - v(sk)), the speaker's DC
(low-passed at 10 Hz) at +100 ms, and the largest DC from +100 ms on. Pass (the family's rule for a fixed amp): no more than
0.1 V DC at +100 ms, and no peak above 1 V (a click, not a thump: about 1/8 W in 8 ohms).

With --switch the speaker switch and its protection (design.DC_PROTECT) sit between the LM3886 and the speaker (the speaker
voltage is then taken after it), and each event also reports when the switch closed and opened (VGS 4.5 / 1.0 V).

    power_cycle.py [--knobs JSON] [--tag NAME] [--switch]          (writes work/power_cycle_<tag>.json)"""
import sys, os, json, argparse, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(ROOT, "tools")); sys.path.insert(0, os.path.dirname(HERE)); sys.path.insert(0, HERE)
from scipy.signal import butter, sosfiltfilt
import tran, slot, design as D, netlist as N, power as PW
SR = 16000
EVENTS = [("power-on", 0.025, None), ("dropout 3 cycles", 5.0, 5.05), ("dropout 300 ms", 9.0, 9.3), ("dropout 2 s", 14.0, 16.0), ("power-off", 22.0, None)]
T_END = 27.0   # (5 s after power-off the LM3886's rails are at ~2 V; below ~1.5 V the macromodel is out of its range)

def envelope():
    pts = [(0, 0), (0.025, 0), (0.026, 1)]
    for nm, a, b in EVENTS[1:-1]: pts += [(a, 1), (a + 5e-4, 0), (b, 0), (b + 5e-4, 1)]
    t = EVENTS[-1][1]; pts += [(t, 1), (t + 5e-4, 0)] + ([(T_END, 0)] if T_END > t + 5e-4 else [])   # (times must rise: "never off" lies past the end)
    return " ".join(f"{t:.17g} {v:g}" for t, v in pts)

# (2026-12-17, the design review's requirement) the parts' own steering diodes (ESDI, the family macro's card: a labeled assumption,
# no sheet gives their curve; hardware/spice/opamp_macro.PROVENANCE.txt) conduct in a power event whenever a pin is held past a
# collapsing rail by a charged capacitor or the speaker: every op-amp's and the LM3886's output, and the op-amps' inputs (OPAMPX).
# Every result reports each junction's peak forward voltage, measured inside ngspice on the full time grid (meas MAX, with its time,
# so the event is named), and the current the ESDI card gives at that voltage. Read against the sheets' +-10 mA absolute maximum on
# those pins: above 10 mA is a finding (part and event); below 1 mA a line in the table.
def diode_probes(txt):
    import re
    inst = []
    for l in txt.splitlines():
        m = re.match(r"^(X\S+) (\S+) (\S+) (\S+) (\S+) (\S+)(?: (\S+))? (OPA\w+|LM3886\w*)\s*$", l)
        if m: inst.append((m.group(1), m.group(2), m.group(3), m.group(4), m.group(5), m.group(6), m.group(8).startswith("OPA")))
    vv = lambda n: "0" if n == "0" else f"v({n})"
    junc = []      # (part, pin label, + side node, - side node): forward when V(+side) - V(-side) > 0
    for nm, ip, im, o, p, q, x in inst:
        pins = [("out", o)] + ([("in+", ip), ("in-", im)] if x else [])
        for lab, n in pins:
            if n == "0": continue
            junc += [(nm, f"{lab} to V+", n, p), (nm, f"{lab} to V-", q, n)]
    save = sorted({f"v({n})" for _, _, a, b in junc for n in (a, b) if n != "0"})
    post = "".join(f"let dj{k} = {vv(a)}-{vv(b)}\nmeas tran pj{k} MAX dj{k}\nunlet dj{k}\n" for k, (_, _, a, b) in enumerate(junc))   # (unlet: one difference vector in memory at a time)
    return junc, save, post
def event_at(t):
    nm = EVENTS[0][0]
    for e, t0, _ in EVENTS:
        if t >= t0: nm = e
    return nm
def esdi_current(v):
    """the ESDI card's current (A) at a forward voltage v across diode + RS (opamp_macro.lib's card, 27 C)"""
    import re, math
    t = open(os.path.join(os.path.dirname(N.MODELS), "opamp_macro.lib")).read()
    c = dict((k.upper(), float(x)) for k, x in re.findall(r"(\w+)=([-+0-9.eE]+)", re.search(r"^\.model ESDI D\((.*)\)", t, re.M).group(1)))
    vt = 1.380649e-23 * 300.15 / 1.602176634e-19 * c.get("N", 1.0); lo, hi = 0.0, max(v, 0.0) / max(c.get("RS", 1e-3), 1e-3) + 1e-12
    if v <= 0: return 0.0
    for _ in range(200):
        i = 0.5 * (lo + hi)
        if i * c.get("RS", 0.0) + vt * math.log(i / c["IS"] + 1) > v: hi = i
        else: lo = i
    return 0.5 * (lo + hi)

# (2026-12-17, the design review's ruling) every point measurement is read from the simulator's own output grid (ngspice's
# interpolation between its time points at 4x the record rate: out.txt), never from the resampled record, whose filter rings at
# steps and at the record's ends.
def raw_grid(r, probes):
    """the solver's own time points (tran.run_segment(points="solver")) where they were kept, the interpolated output grid otherwise"""
    if "_raw" in r: g = dict(r["_raw"])
    else:
        a = np.loadtxt(os.path.join(r["_dir"], "out.txt")); g = {n: a[:, 2 * k + 1] for k, n in enumerate(probes)}; g["_t"] = a[:, 0]
    if "pox" in g: g["spk_hot"] = g["pox"]
    if "xspk.g" in g: g["vgs"] = g["xspk.g"] - g["xspk.s"]
    return g
# gate levels (the design review's block decision, principle 2): the op-amps at their sheet-minimum total supply plus 1 V on their
# actual rail (the OPA2134's 5 V: a 6 V span on +-15 V), the LM3886 at +-11 V
GATE_OPAMP_SPAN = 6.0; GATE_PA = 11.0
def measure(r, sr):
    t = r["_t"]; at = lambda y, tt: float(np.interp(tt, t, y))
    def first(mask, k0, k1):
        idx = np.flatnonzero(mask[k0:k1]); return (k0 + idx[0]) if len(idx) else None
    y = r.get("spk_hot", r["po"]) - r["sk"]; sos = butter(2, 10, fs=sr, output="sos"); tg = np.arange(0, t[-1], 1 / sr); dc = np.interp(t, tg, sosfiltfilt(sos, np.interp(tg, t, y))); out = {}   # (the slow part needs an even grid; the peaks do not)
    for i, (nm, t0, t1) in enumerate(EVENTS):
        k0 = int(np.searchsorted(t, t0)); tend = EVENTS[i + 1][1] if i + 1 < len(EVENTS) else T_END
        k1 = int(np.searchsorted(t, tend)) - 1; tn = (t1 + 0.1) if t1 else t0 + 0.1; kn = int(np.searchsorted(t, tn))
        te = t[k1]
        o = {"peak_v": round(float(np.max(np.abs(y[k0:k1]))), 3), "dc_at_100ms_v": round(float(dc[kn]), 4),
             "max_dc_after_100ms_v": round(float(np.max(np.abs(dc[kn:k1]))), 4),
             "rails_at_end_v": [round(at(r[n], te), 2) for n in ("vps", "vns", "vp15", "vn15", "vjf")], "end_s": round(float(te), 4),
             "mute_at_end": round(at(r["mf"], te), 3)}
        km = first(r["mf"] < 0.5, k0, k1)                                   # the mute engaging within the event's span
        ku = first(r["mf"] > 0.5, km, k1) if km is not None else None       # and releasing after it
        o["muted_at_s"] = round(float(t[km]), 4) if km is not None else None
        o["unmuted_at_s"] = round(float(t[ku]), 4) if ku is not None else None
        if km is not None: o["rails_at_mute_v"] = [round(float(r[n][km]), 2) for n in ("vps", "vns", "vp15", "vn15")]
        if "vgs" in r:   # the speaker switch: opening (VGS < 1.0 V) within the span, and closing again (> 4.5 V) after it
            ko = first(r["vgs"] < D.DC_PROTECT["vgs_off"], k0, k1); kc = first(r["vgs"] > D.DC_PROTECT["vgs_on"], ko if ko is not None else k0, k1)
            o["switch_opened_at_s"] = round(float(t[ko]), 4) if ko is not None else None
            o["switch_closed_at_s"] = round(float(t[kc]), 4) if kc is not None else None
            if ko is not None: o["rails_at_switch_open_v"] = [round(float(r[n][ko]), 2) for n in ("vps", "vns", "vp15", "vn15")]
            o["vgs_at_end_v"] = round(at(r["vgs"], te), 2)
        kp = first((r["vps"] < GATE_PA) | (-r["vns"] < GATE_PA), k0, k1); ko6 = first((r["vp15"] - r["vn15"]) < GATE_OPAMP_SPAN, k0, k1)
        o["pa_gate_at_s"] = round(float(t[kp]), 4) if kp is not None else None           # the LM3886's +-11 V gate crossed
        o["opamp_gate_at_s"] = round(float(t[ko6]), 4) if ko6 is not None else None      # the op-amps' 6 V span crossed
        if kp is not None:
            o["muted_before_pa_gate_s"] = round(float(t[kp] - t[km]), 4) if km is not None and km <= kp else None
            if "vgs" in r: o["switch_open_before_pa_gate_s"] = round(float(t[kp] - t[ko]), 4) if ko is not None and ko <= kp else None
        o["pass"] = bool(abs(o["dc_at_100ms_v"]) <= 0.1 and o["max_dc_after_100ms_v"] <= 0.1 and o["peak_v"] <= 1.0)
        out[nm] = o
    return out

if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--knobs", default="{}"); ap.add_argument("--tag", default="defaults"); ap.add_argument("--no-mute", action="store_true"); ap.add_argument("--t-end", type=float); ap.add_argument("--beta", type=float); ap.add_argument("--tmax-us", type=float)
    ap.add_argument("--switch", action="store_true", help="the speaker switch and its protection in (design.DC_PROTECT): the speaker after it")
    ap.add_argument("--pa-card", default=None, help="an LM3886 card of models.lib, e.g. LM3886_IQMAX"); ap.add_argument("--smooth", action="store_true"); ap.add_argument("--solver", default=None, choices=sorted(tran.SOLVERS))
    a = ap.parse_args()
    if a.t_end: T_END = a.t_end
    kn = json.loads(a.knobs); x = np.zeros(int(T_END * SR))
    probes = ("po", "sk", "vps", "vns", "vp15", "vn15", "vjf", "mf", "pinp") + (("pox", "xspk.g", "xspk.s") if a.switch else ())
    bk = dict(envelope=envelope(), switch=a.switch, pa_card=a.pa_card, beta=a.beta, mute=not a.no_mute, smooth=a.smooth)
    djunc, dsave, dpost = diode_probes(PW.build(kn, **bk))
    with slot.spice_slot():
        r = tran.run_segment(x, kn, sr=SR, os_rate=4, probes=probes, tag="pwr", nice=10, solver=a.solver, build=PW.build, build_kw=bk, keep=True, tmax_us=a.tmax_us,
                             save_extra=dsave, post=dpost, points="solver")
    import re as _re
    dv = {k: (float(v), float(t)) for k, v, t in _re.findall(r"^(pj\d+)\s*=\s*([-+0-9.eE]+) at=\s*([-+0-9.eE]+)", r["_log"], _re.M)}
    assert len(dv) == len(djunc), (len(dv), len(djunc), r["_log"][-800:])
    jrows = []
    for k, (nm, lab, _, _) in enumerate(djunc):
        v, t = dv[f"pj{k}"]; i = esdi_current(v)
        jrows.append({"part": nm, "junction": lab, "peak_v": round(v, 4), "peak_a": float(f"{i:.4g}"), "at_s": round(t, 4), "event": event_at(t)})
    jrows.sort(key=lambda z: -z["peak_a"])
    if a.switch: r["spk_hot"] = r["pox"]; r["vgs"] = r["xspk.g"] - r["xspk.s"]
    np.savez(os.path.join(ROOT, "work", f"power_cycle_{a.tag}.npz"), **{k: v for k, v in r.items() if not k.startswith("_")}, sr=SR)
    res = {"knobs": kn, "design_mute": getattr(D, "PA_MUTE", {}).get("desc", "none (pin 8 to V- through 22k)"), "secs": round(r["_secs"]),
           "stamp": r["_stamp"], "events": measure(raw_grid(r, probes), SR * 4), "measured_on": "every time point the solver took",
           "steering_diodes": {"card": "ESDI (opamp_macro.lib 8562de12; a labeled assumption, read against the sheets' +-10 mA)",
                               "worst": jrows[0], "findings_over_10mA": [z for z in jrows if z["peak_a"] > 10e-3],
                               "between_1_and_10mA": [z for z in jrows if 1e-3 < z["peak_a"] <= 10e-3], "count": len(jrows), "all": jrows}, "solver": (a.solver or "house options") + (f", tmax {a.tmax_us:g} us" if a.tmax_us else "")}
    json.dump(res, open(os.path.join(ROOT, "work", f"power_cycle_{a.tag}.json"), "w"), indent=1); print(json.dumps(res, indent=1))
