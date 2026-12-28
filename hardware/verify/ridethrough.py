"""Mains ride-through, two-sided (SPDX-License-Identifier: AGPL-3.0-or-later), 2026-12-23.
The rule: a complete loss of the mains for 40 ms (two 50 Hz cycles) at 108 V, idle and at full power, must not mute; and for a loss
that lasts, the mute must be on before the levels it protects are lost: the LM3886's +-11 V, and the op-amps' sheet-minimum supply
plus 1 V (a 6 V span on +-15 V). Both at the same corner: the LM3886 on its maximum quiescent current (85 mA),
the reservoirs (C_RES, C_LOC, the doubler's) at -20 %, and a 6.4 ohm resistive load (8 ohm at -20 %) in place of the speaker.
The registered power deck (spice/power.py), with this timeline: mains on at 0.025 s; the loss at t_loss; the mains off at
t_off; read to t_end. Both losses start 2.5 ms ahead of a crest, so the reservoirs are at their lowest (nothing recharges them for the
40 ms plus the rest of a half cycle).
The mute's 10 uF delay capacitor takes about 30 s to settle; it starts at --mc0 (an .ic; -24 V puts it near its settled -16.7 V at 108 V by the loss, and the result reports it), or cold
with --mc0 0. Settled is the later mute (the worst case for must-fire); a capacitor still charging is the earlier one.
Pin 8's current is read against the data sheet's 0.5 mA (guaranteed un-muted) as well as the model's 0.35 mA typical.

    ridethrough.py --tag NAME [--amp VOLTS] [--freq HZ] [--knobs JSON] [--mc0 V] [--sr 16000]
(writes work/ridethrough_<tag>.json and .npz)"""
import sys, os, json, argparse, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE)); sys.path.insert(0, HERE)
import power_cycle as PC
from power_cycle import D, N, PW, slot, tran

def measure(g, t_loss, t_off, t_end):
    t = g["_t"]; at = lambda y, tt: float(np.interp(tt, t, y)); span = g["vp15"] - g["vn15"]
    low = np.minimum(g["vps"], -g["vns"]); first = lambda m, a, b: (float(t[np.flatnonzero(m & (t >= a) & (t < b))[0]]) if np.any(m & (t >= a) & (t < b)) else None)
    ms = lambda x, t0: None if x is None else round((x - t0) * 1e3, 2)
    w = (t >= t_loss) & (t < t_loss + 0.1); b = (t >= t_loss - 0.05) & (t < t_loss)
    y = g["pox"] - g["sk"]; i8 = g["i:VM8"]
    r = {"before_loss": {"speaker_peak_v": [round(float(y[b].min()), 2), round(float(y[b].max()), 2)], "speaker_rms_v": round(float(np.sqrt(np.mean(y[b] ** 2))), 2),
                         "vps_min_max": [round(float(g["vps"][b].min()), 2), round(float(g["vps"][b].max()), 2)], "vpr_min": round(float(g["vpr"][b].min()), 2),
                         "pin8_ma": round(float(i8[b].min()) * 1e3, 3), "mute_supply_v": round(at(g["mn"], t_loss), 2), "mute_delay_cap_v": round(at(g["mc"], t_loss), 2)},
         "loss_40ms": {"pin8_min_ma": round(float(i8[w].min()) * 1e3, 3), "pin8_min_at_ms": ms(float(t[w][np.argmin(i8[w])]), t_loss), "mute_factor_min": round(float(g["mf"][w].min()), 4),
                       "pin8_under_0.5mA_at_ms": ms(first(i8 < 0.5e-3, t_loss, t_loss + 0.1), t_loss), "muted_at_ms": ms(first(g["mf"] < 0.5, t_loss, t_loss + 0.1), t_loss),
                       "vps_min": round(float(g["vps"][w].min()), 2), "vns_max": round(float(g["vns"][w].max()), 2), "vpr_min": round(float(g["vpr"][w].min()), 2),
                       "vp15_min": round(float(g["vp15"][w].min()), 2), "vn15_max": round(float(g["vn15"][w].max()), 2), "vjf_min": round(float(g["vjf"][w].min()), 2),
                       "mute_supply_v_at_40ms": round(at(g["mn"], t_loss + 0.04), 2), "pa_gate_crossed_at_ms": ms(first(low < PC.GATE_PA, t_loss, t_loss + 0.1), t_loss),
                       "switch_vgs_min": round(float(g["vgs"][w].min()), 2)}}
    r["loss_40ms"]["must_not_fire"] = bool(r["loss_40ms"]["mute_factor_min"] > 0.5 and r["loss_40ms"]["pin8_under_0.5mA_at_ms"] is None)
    m1 = first(i8 < 0.5e-3, t_off, t_end); m2 = first(g["mf"] < 0.5, t_off, t_end); m3 = first(g["mf"] < 0.01, t_off, t_end)
    gp = first(low < PC.GATE_PA, t_off, t_end); go = first(span < PC.GATE_OPAMP_SPAN, t_off, t_end); so = first(g["vgs"] < D.DC_PROTECT["vgs_off"], t_off, t_end)
    gate = min([x for x in (gp, go) if x is not None], default=None)
    r["power_off"] = {"pin8_under_0.5mA_at_ms": ms(m1, t_off), "muted_at_ms": ms(m2, t_off), "fully_muted_at_ms": ms(m3, t_off), "pa_gate_at_ms": ms(gp, t_off), "opamp_gate_at_ms": ms(go, t_off),
                      "switch_opened_at_ms": ms(so, t_off), "rails_at_mute_v": None if m2 is None else [round(at(g[n], m2), 2) for n in ("vps", "vns", "vp15", "vn15")],
                      "lead_ms": None if (m3 is None or gate is None) else round((gate - m3) * 1e3, 2)}
    # muted fully (pin 8's typical transition finished) before the first gate level: must-fire
    r["power_off"]["must_fire"] = None if gate is None else bool(m3 is not None and m3 <= gate)
    return r

def measure_play(g, t0):
    """the mains on throughout: the lowest rails and pin 8 while playing (the mute must never come near firing)"""
    w = g["_t"] >= t0; low = lambda a, b: round(float(np.minimum(g[a], -g[b])[w].min()), 2); y = (g["pox"] - g["sk"])[w]
    return {"playing": {"chip_rail_min": low("vps", "vns"), "reservoir_min": low("vpr", "vnr"), "reg15_min": low("vp15", "vn15"), "pin8_min_ma": round(float(g["i:VM8"][w].min()) * 1e3, 3),
                        "mute_factor_min": round(float(g["mf"][w].min()), 4), "speaker_peak_v": [round(float(y.min()), 2), round(float(y.max()), 2)], "never_fires": bool(g["mf"][w].min() > 0.5 and g["i:VM8"][w].min() >= 0.5e-3)}}

def chords(t, amp):
    """hard playing: an A power chord strummed twice, then a held low E (the suite's plucks), the peak at amp"""
    import paths; sys.path.insert(0, paths.suite_dir()); import amp_sanity as A
    sr = round(1 / (t[1] - t[0])); x = np.zeros(len(t))
    for t0, fs, du in ((2.5, (110.0, 164.81, 220.0), 0.6), (3.1, (110.0, 164.81, 220.0), 0.9), (4.0, (82.41,), 1.5)):
        c = sum(A.pluck(sr / f, du, 1.0, np.random.default_rng(5 + k)) for k, f in enumerate(fs)); i = int(t0 * sr); c = c[:len(x) - i]; x[i:i + len(c)] = c * amp / np.abs(c).max()
    return x

if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--tag", required=True); ap.add_argument("--amp", type=float, default=0.0, help="the sine's peak at the pickup's EMF (V); 0 = idle")
    ap.add_argument("--freq", type=float, default=220.0); ap.add_argument("--knobs", default="{}"); ap.add_argument("--mc0", type=float, default=-24.0); ap.add_argument("--play", action="store_true", help="no loss at all: hard chords and a held note with the mains on"); ap.add_argument("--sr", type=int, default=16000)
    ap.add_argument("--mains", type=float, default=108 / 120); ap.add_argument("--cres", type=float, default=0.8); ap.add_argument("--main", type=float, default=1.0, help="the reservoirs ahead of Sag as another part: 1.5 = 15 mF"); ap.add_argument("--load", type=float, default=6.4)
    ap.add_argument("--t-loss", type=float, default=3.5); ap.add_argument("--t-off", type=float, default=4.5); ap.add_argument("--t-end", type=float, default=6.5); ap.add_argument("--tmax-us", type=float, default=2.0)
    ap.add_argument("--pa-card", default="LM3886_IQMAX")
    ap.add_argument("--trip", default=str(PW.MB.SET), help="the rail-level mute's falling level, V, or none: without it (to find the window)")
    a = ap.parse_args(); trip = None if a.trip == "none" else float(a.trip)
    crest = lambda t: round(t * 120) / 120 - 2.5e-3
    t_loss, t_off = crest(a.t_loss), crest(a.t_off)
    PC.EVENTS = [("power-on", 0.025, None), ("loss 40 ms", t_loss, t_loss + 0.04), ("power-off", t_off, None)]; PC.T_END = a.t_end
    if a.play: PC.EVENTS = [("power-on", 0.025, None), ("(never off)", 1e3, None)]
    kn = json.loads(a.knobs); t = np.arange(int(a.t_end * a.sr)) / a.sr
    x = a.amp * np.sin(2 * np.pi * a.freq * t) * np.clip((t - 2.5) / 0.05, 0, 1)      # the signal from 2.5 s on
    if a.play: x = chords(t, a.amp)
    probes = ("po", "sk", "vps", "vns", "vp15", "vn15", "vjf", "mf", "pinp", "vpr", "vnr", "mn", "mc", "pox", "xspk.g", "xspk.s", "d2", "s2b", "g2") + (("mbt",) if trip else ())   # (the last three: Q2 while the rails rise and fall)
    bk = dict(envelope=PC.envelope(), mains=a.mains, cres=a.cres, main=a.main, pa_card=a.pa_card, load=a.load, mute_ic=a.mc0 or None, smooth=True, trip=trip, mute_settle=(-16.7, t_loss - 0.2) if trip and a.mc0 else None)
    with slot.spice_slot():
        r = tran.run_segment(x, kn, sr=a.sr, os_rate=4, probes=probes, currents=("VM8",), tag="ride", nice=10, build=PW.build, build_kw=bk, solver="robust", keep=True, tmax_us=a.tmax_us)
    g = PC.raw_grid(r, probes + ("i:VM8",)); g["vgs"] = g["xspk.g"] - g["xspk.s"]
    np.savez(os.path.join(ROOT, "work", f"ridethrough_{a.tag}.npz"), **{k: v.astype(np.float32 if k != "_t" else np.float64) for k, v in g.items()})
    res = {"tag": a.tag, "sources": N.src_hash(), "pa_card": a.pa_card, "stamp": r["_stamp"], "op": r["_op"], "knobs": kn, "mains": a.mains, "reservoirs": a.cres, "main_reservoirs": a.main, "trip": trip, "load_ohm": a.load,
           "signal": f"{a.amp:g} V peak EMF, {a.freq:g} Hz" if a.amp else "idle", "played": "chords, held low E" if a.play else None, "mute_delay_cap_start_v": a.mc0, "t_loss": t_loss, "t_off": t_off, "dir": os.path.basename(r["_dir"]), "secs": round(r["_secs"]),
           "solver": "robust", "tmax_us": a.tmax_us, **(measure_play(g, 2.5) if a.play else measure(g, t_loss, t_off, a.t_end))}
    json.dump(res, open(os.path.join(ROOT, "work", f"ridethrough_{a.tag}.json"), "w"), indent=1); print(json.dumps(res, indent=1))
