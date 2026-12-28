"""The speaker switch against the real rails (SPDX-License-Identifier: AGPL-3.0-or-later), 2026-12-23: the registered power deck (spice/power.py), silent input or a loud one.
  cold90 cold100 cold110   power-on at 108 / 120 / 132 V: the switch must not close before the chip's rails (95 % of where they stand at the end) and both 15 V rails
                           (14.5 V) stand
  off0.1 off0.5 off2       nominal, idle: the mains off at 1.5 s and on again after that many seconds. How far the +15 V rail falls, whether the mute fired, how long the switch
                           is open; at no moment may the switch be closed with the chip un-muted while a chip rail is under 16.49 V (the mute's falling level less its spread) or
                           a 15 V rail under 14 V
  loud0.1 loud0.5          the same with 220 Hz clipped at every stage, Sag 10: the rails fall fastest
  worstrest worstloud      the mains lost for good at 108 V with everything against the mute: both 15 V regulators need the full 3 V across them, the windings at their highest (0.434 ohm), every
                           reservoir -20 %, the chip's largest quiescent current, the trip at its lowest (mute_block.corners). At rest: defaults, Sag 0. Loud: 220 Hz clipped at every stage, Sag 0.
                           Judged by ear's measure, not by a rail: at rest the speaker, 20 Hz to 20 kHz, stays under 8.9 mV (20 dB over the hiss) from the loss to the end. Loud: until
                           the mute has closed every cycle's level is within 0.5 dB of the same amp with regulators that need nothing (worstloudref), and from 50 ms after that the
                           speaker is under 8.9 mV. Both: the switch's opening, the 22 V rail of the JFETs and its regulator's input are printed.
The mute's delay capacitor starts charged for the off / loud cases (it takes 3 s from cold), so that the amp plays when the mains goes. Node levels only: no click is judged here.
    switch_mains.py CASE ... | report            -> work/switch_mains/CASE.json, kept until the sources change"""
import json, os, sys, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE)); sys.path.insert(0, HERE)
import power_cycle as PC
from power_cycle import D, N, PW, slot, tran
import mute_block as MB
OUT = os.path.join(ROOT, "work", "switch_mains"); SR = 16000; SR48 = 48000; T0 = 1.5; ON = 0.025
PR = ("po", "sk", "vps", "vns", "vp15", "vn15", "vjf", "mf", "vpr", "pdl", "hd1", "hdb", "pox", "xspk.g", "xspk.s")
CASES = {f"cold{m}": (m / 100, None, 0) for m in (90, 100, 110)} | {f"off{d}": (1.0, d, 0) for d in (0.1, 0.5, 2)} | {f"loud{d}": (1.0, d, 0.5) for d in (0.1, 0.5)}
WORST = dict(cres=0.8, pa_card="LM3886_IQMAX", rw=0.434, vreg=3.0, trip=(round(min(MB.corners()[0]) - 0.005, 2), 2e-3)); LIM = 8.9e-3; F0 = 220.0
SETTLED = -18.0   # the mute's delay capacitor when the amp has been on for a minute. Power-on empties it and it needs some 30 s, so the runs hold it there until 0.1 s before the loss. (Until 2026-12-25 only its starting value was set: worstrest ran muted from the start and passed for nothing. `live` stops that.)
def live(t, mf, vgs, t1): i = (t > t1 - 0.05) & (t < t1); return bool(mf[i].min() > 0.9 and vgs[i].min() > 4.5)   # playing, and its switch closed, just before the loss
WCASES = {"worstrest": (0, WORST), "worstloud": (0.5, WORST), "worstloudref": (0.5, dict(WORST, vreg=0.0))}
def worst(nm):
    fn = f"{OUT}/{nm}.json"
    amp, kw = WCASES[nm]; t1 = round(T0 * 120) / 120 - 2.5e-3; T = t1 + (0.25 if nm.endswith("ref") else 0.6 if amp else 1.1); t = np.arange(int(T * SR48)) / SR48
    kn = dict(gain=10, treble=10, bass=10, master=10, clip=0, shade=0, reverb=0, sag=0) if amp else dict(sag=0); x = amp * np.sin(2 * np.pi * F0 * t) * np.clip((t - 1.0) / 0.05, 0, 1)
    env = f"0 0 {ON} 0 {ON + 1e-3:g} 1 {t1:.9g} 1 {t1 + 1e-5:.9g} 0"
    for sv, tm in (("gear", 2.0), ("robust", 4.0), ("gear", 1.0)):   # (2026-12-25) the trapezoidal set stopped at the mute's trip (worstrest, 1.9555 s, node xa); DESIGN.md, "Solver for whole-amp transients"
        try:
            with slot.spice_slot(2): r = tran.run_segment(x, kn, sr=SR48, os_rate=4, probes=PR + ("mc", "mbt", "vjr", "vnr"), currents=("VM8",), tag="swm", nice=10, build=PW.build, build_kw=dict(envelope=env, mains=0.9, smooth=True, mute_ic=SETTLED, mute_settle=(SETTLED, t1 - 0.1), **kw), solver=sv, keep=True, tmax_us=tm, level=bool(amp))
            break
        except RuntimeError as e: print(f"   {nm}: the {sv} set at {tm:g} us stopped: {str(e)[-160:]}", flush=True)
    else: print(f"  {nm}: FAIL, no solver set finishes"); return
    g = PC.raw_grid(r, PR + ("mc", "mbt", "vjr", "vnr", "i:VM8")); import shutil; shutil.rmtree(r["_dir"], ignore_errors=True)
    np.savez(f"{OUT}/{nm}_wave.npz", src=N.src_hash(), stamp=r["_stamp"], y=(r["pox"] - r["sk"]).astype(np.float32), t=g["_t"], **{k: g[k].astype(np.float32) for k in ("vpr", "vnr", "vps", "vns", "vp15", "vn15", "vjf", "vjr", "mf", "mbt", "mc", "xspk.g", "xspk.s", "i:VM8")})
    json.dump(dict(src=N.src_hash(), stamp=r["_stamp"], secs=round(r["_secs"]), t1=t1, solver=f"{sv}, {tm:g} us", corner={k: str(v) for k, v in kw.items()}), open(fn, "w")); print(nm, f"{r['_secs']:.0f} s", r["_stamp"], flush=True)
def judge(nm):
    from scipy.signal import butter, sosfilt
    if not all(os.path.exists(f"{OUT}/{n}_wave.npz") for n in ([nm] if nm == "worstrest" else [nm, nm + "ref"])): print("  missing", nm); return 1
    z = np.load(f"{OUT}/{nm}_wave.npz"); m = json.load(open(f"{OUT}/{nm}.json")); t1 = m["t1"]; t = z["t"]; y = z["y"].astype(float); ty = np.arange(len(y)) / SR48; first = lambda q, a=t1: float(t[q & (t >= a)][0]) if (q & (t >= a)).any() else None
    res = np.minimum(z["vpr"], -z["vnr"]); reg = np.minimum(z["vp15"], -z["vn15"]); vgs = z["xspk.g"] - z["xspk.s"]; tt = first(z["mbt"] < -2); tm = first(z["mf"] < 0.01); to = first(vgs < 1.0); at = lambda v, a: float(np.interp(a, t, v)); t11 = first(np.minimum(z["vps"], -z["vns"]) < 11.0)
    if not live(t, z["mf"], vgs, t1): print(f"  {nm}: FAIL, void: the amp was muted or its switch open before the loss"); return 1
    if tt is None or tm is None: print(f"  {nm}: FAIL, no trip or no mute"); return 1
    bp = butter(2, (20, 20000), "bp", fs=SR48, output="sos"); pk = lambda a, b: (lambda s: float(np.abs(sosfilt(bp, s - s[0])).max()))(y[int(a * SR48):int(b * SR48)]); end = ty[-1] - 0.002
    if nm == "worstrest": quiet = pk(t1, end); ok = quiet <= LIM; txt = f"the speaker from the loss to the end {1e3 * quiet:.2f} mV"
    else:
        w = np.load(f"{OUT}/{nm}ref_wave.npz")["y"].astype(float); n = int(round(SR48 / F0)); k = np.arange(int(t1 * SR48), min(int(tm * SR48), len(w)) - n, n); lv = np.array([20 * np.log10(np.sqrt(np.mean(y[i:i + n] ** 2) / np.mean(w[i:i + n] ** 2))) for i in k])
        df = np.array([20 * np.log10(np.sqrt(np.mean((y[i:i + n] - w[i:i + n]) ** 2) / np.mean(w[i:i + n] ** 2))) for i in k]); quiet = pk(tm + 0.05, end); ok = quiet <= LIM and np.abs(lv).max() <= 0.5
        b = (k + n) / SR48 <= tt; pt = lambda q: f"at most {np.abs(lv[q]).max():.3f} dB from the amp with ideal regulators, the difference {df[q].max():.0f} dB against it" if q.any() else (lambda e, r: f"(under one cycle) the difference {20 * np.log10(np.sqrt(np.mean(e ** 2) / np.mean(r ** 2))):.0f} dB against it")((y - w[:len(y)] if len(w) >= len(y) else y[:len(w)] - w)[int(tt * SR48):int(tm * SR48)], w[int(tt * SR48):int(tm * SR48)])
        txt = f"the speaker, cycle by cycle: from the loss to the trip {pt(b)}; from the trip to the mute closing {pt(~b)}; the first 50 ms after it a peak of {1e3 * pk(tm, tm + 0.05):.2f} mV, from then on {1e3 * quiet:.2f} mV (the rail comparators switch over 2 mV here, not the card's 0.2, so that the run gets past the trip; their offset allowance is 4 mV)"
    ms = lambda a: "never in this run" if a is None else f"{1e3 * (a - tt):.1f} ms"
    print(f"  {nm:9s} trips {1e3 * (tt - t1):.1f} ms after the loss at {at(res, tt):.2f} V; mute closed {ms(tm)} later: reservoir {at(res, tm):.2f}, 15 V rails {at(reg, tm):.2f} V; {txt}; from the trip: switch open {ms(to)}, chip's rails under 11 V {ms(t11)}; "
          f"JFETs' rail {at(z['vjf'], t1):.3f} V before the loss, {at(z['vjf'], tt):.3f} at the trip, {at(z['vjf'], tm):.3f} at the mute, its regulator's input {at(z['vjr'], tt):.1f} V  {'ok' if ok else 'FAIL'}"); return int(not ok)
def run(nm):
    if nm in WCASES: return worst(nm)
    fn = f"{OUT}/{nm}.json"
    if os.path.exists(fn) and json.load(open(fn))["src"] == N.src_hash(): return
    mains, off, amp = CASES[nm]; t1 = round(T0 * 120) / 120 - 2.5e-3; T = 1.5 if off is None else t1 + off + 1.6
    env = f"0 0 {ON} 0 {ON + 1e-3:g} 1" + (f" {t1:.9g} 1 {t1 + 5e-4:.9g} 0 {t1 + off:.9g} 0 {t1 + off + 5e-4:.9g} 1" if off else ""); t = np.arange(int(T * SR)) / SR
    kn = dict(gain=10, treble=10, bass=10, master=10, clip=0, shade=0, reverb=0, sag=10) if amp else {}; x = amp * np.sin(2 * np.pi * 220 * t) * np.clip((t - 1.0) / 0.05, 0, 1)
    with slot.spice_slot(2): r = tran.run_segment(x, kn, sr=SR, os_rate=4, probes=PR, currents=("VM8",), tag="swm", nice=10, build=PW.build, build_kw=dict(envelope=env, mains=mains, smooth=True, mute_ic=SETTLED if off else None, mute_settle=(SETTLED, t1 - 0.1) if off else None), solver="robust", keep=True, tmax_us=4.0)
    g = PC.raw_grid(r, PR + ("i:VM8",)); import shutil; shutil.rmtree(r["_dir"], ignore_errors=True); t = g["_t"]; np.savez(f"{OUT}/{nm}_rails.npz", src=N.src_hash(), stamp=r["_stamp"], **{k: g[k].astype(np.float32) for k in ("vp15", "vn15", "vjf")}, t=t); vgs = g["xspk.g"] - g["xspk.s"]; chip = np.minimum(g["vps"], -g["vns"]); reg = np.minimum(g["vp15"], -g["vn15"])
    o = dict(src=N.src_hash(), stamp=r["_stamp"], secs=round(r["_secs"])); first = lambda m, a=0.0: float(t[m & (t >= a)][0]) if (m & (t >= a)).any() else None; r3 = lambda v: None if v is None else round(float(v), 3)
    if off is None:
        up = lambda y, lim: float(t[y < lim][-1]) if (y < lim).any() else 0.0   # the last moment it was under its level: it stands from then on
        a = up(np.where(t < T, chip, 99), 0.95 * np.median(chip[t > T - 0.1])); b = up(reg, 14.5); c = first(vgs > 1.0); j = up(g["vjf"], 0.95 * np.median(g["vjf"][t > T - 0.1]))
        o.update(chip_rails_stand_s=r3(a - ON), reg15_stand_s=r3(b - ON), jfet_rail_95_s=r3(j - ON), switch_starts_to_close_s=r3(None if c is None else c - ON), switch_closed_s=r3(None if first(vgs > 4.5) is None else first(vgs > 4.5) - ON), ok=bool(c is not None and c > max(a, b)))
    else:
        assert live(t, g["mf"], vgs, t1), "void: the amp was muted or its switch open before the loss"
        w = t >= t1; back = t1 + off; op = w & (vgs < 1.0); bad = w & (vgs > 1.0) & (g["mf"] > 0.01) & ((chip < 16.49) | (reg < 14.0)); s = first(op); e = None if s is None else first(vgs > 1.0, max(s, back))
        o.update(reg15_least_v=r3(g["vp15"][w].min()), chip_rail_least_v=r3(chip[w].min()), reservoir_least_v=r3(g["vpr"][w].min()), hold_cap_end_least_v=r3(g["hd1"][w].min()), muted_at_s=r3(None if first(g["mf"] < 0.01, t1) is None else first(g["mf"] < 0.01, t1) - t1),
                 unmuted_again=bool(g["mf"][-1] > 0.5), switch_opened_at_s=r3(None if s is None else s - t1), switch_closing_after_return_s=r3(None if e is None else e - back), unsafe_ms=r3(1e3 * np.sum(np.diff(t, prepend=t[0])[bad])), ok=bool(not bad.any()))
    json.dump(o, open(fn, "w"), indent=1); print(nm, json.dumps(o), flush=True)
def report():
    n = sum(judge(c) for c in ("worstrest", "worstloud")); st = {json.load(open(f"{OUT}/{c}.json"))["stamp"] for c in WCASES if os.path.exists(f"{OUT}/{c}.json")}
    for nm in CASES:
        fn = f"{OUT}/{nm}.json"
        if not os.path.exists(fn): print("  missing", nm); n += 1; continue
        o = json.load(open(fn)); n += not o["ok"]; st.add(o["stamp"]); print(f"  {nm:8s} " + ", ".join(f"{k} {v}" for k, v in o.items() if k not in ("src", "stamp", "secs")))
    print(f"switch_mains: {'PASS' if not n else 'FAIL'}, {n} of {len(CASES) + 2} cases failed or missing   " + " | ".join(sorted(st)))
if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    if sys.argv[1:] == ["report"]: report()
    else: [run(c) for c in (sys.argv[1:] or CASES)]
