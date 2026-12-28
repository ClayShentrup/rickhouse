"""The mains side: what the fuse, the bridge and the windings carry (SPDX-License-Identifier: AGPL-3.0-or-later), 2026-12-24. The registered deck's own supply lines (transformer, bridge,
reservoirs, Sag at 0, the regulators' draw), the power chip at its quiescent current.
  on     switched on at the mains' peak and at its zero, 108 / 120 / 132 V: peak winding and primary current, primary I2t over 10 ms, 20 ms and 0.5 s. The magnetizing inrush is not in the
         netlist: its bound is one half-cycle at sqrt(2) V over the primary's resistance alone (the core saturated), added below.
  run    a steady 100 Hz load on both rails at the largest supply current cleanpower.py finds, given in A per rail: primary rms against the fuse
The primary's current is the two halves' over the turns ratio (20 / 120), as in a push-pull rectifier: i = (ia - ib) / 6. RP: 1.79 ohm, from the load test on the sheet of the same maker's
200 VA AN-2225 (an assumption for the AS-2220, whose sheet gives none). Fuse F1: Littelfuse 218 series, T6.3A 250 V, 021806.3MXP: nominal melting I2t 198.5 A2s.
Limits of on and run: inrush and magnetizing bound together at most the share of the melting I2t that 3,000 switch-ons allow (below), the running current at most 70 % of the rating.     mains_side.py on | run AMPS_PER_RAIL | fuses F1 F2 [90 | 94: the cutoff, 90 if not given]
  fuses  (2026-12-24) F1 in the live wire, F2 and F3 in the two secondary leads ahead of the bridge, and a thermal cutoff on the transformer (SEFUSE SF90R0: opens at 88 to 92 C, rated 94 C, holds 79 C;
         SF94R0: 92 to 96, 99, 84; a one-time part). Limits: the everyday pulse at most the share of the melting I2t that 3,000 switch-ons allow (Littelfuse, Fuseology Design Guide, pulse cycle withstand: 22 % 100,000 times, 29 %
         10,000, 38 % 1,000, 48 % 100; a line in log against log between them); the most worst.py finds for this netlist at most 90 % of F2 and 70 % of F1, 4 ohm by mistake at most their rating (no result there is a FAIL here); a short's heat
         at most 60 C in any winding with none carried off; an endless overload (1.5 times F2 for ever: the sheet's one hour or more) ends by the cutoff with the winding at most 150 C (class A in a fault);
         playing the loudest without a pause leaves the winding at 100 C at most and the surface 10 C under what the cutoff holds, and a tone that never ends does not open it. Surface: free convection and radiation (0.9) from the top and the side, nothing through the foot, as for the
         UH-20; size and core loss of the AS-2224's sheet (the same maker's 200 VA, 24 V: 4.6 x 2.2 in, 3.2 W at 120 V, 5.6 W at 140 V). ASSUMED: 0.25 ohm per secondary and 1.79 ohm for the primaries
         (another transformer's sheet), copper at 4 A/mm2, 40 C outside and 8 C more in the box, the winding 20 C over the surface at the rated copper loss and in proportion to all the heat, the core's too: it leaves through the winding"""
import os, sys, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from spice import run, wr, N
import power as PW, slot, cleanpower as C
N_WORK = os.path.join(os.path.dirname(os.path.dirname(HERE)), "work")
RP = 1.79; NT = 20 / 120; IFU = 6.3
MELT = {3.15: 38.15, 4: 69.1, 5: 111.0, 6.3: 198.5}; RS, RATED = 0.25, 5.0; HOLD, OPEN = {90: (79, 94), 94: (84, 99)}[int(sys.argv[4]) if len(sys.argv) > 4 else 90]; STEP, MORE = 20.0, 1.2   # the winding over the surface at the rated copper loss, C: assumed, so every limit has to hold with 20 % more too
def pulses(x): return 10 ** float(np.interp(np.log10(x), np.log10([.22, .29, .38, .48]), [5, 4, 3, 2])) if x <= .48 else 0   # switch-ons a fuse stands at that share of its melting I2t
def surface(W, ta=48.0, D=4.6 * .0254, H=2.2 * .0254):
    af, sd, T = np.pi * D * D / 4, np.pi * D * H, ta + 20
    for _ in range(200): x = max(T - ta, .1); hr = .9 * 5.67e-8 * ((T + 273) ** 2 + (ta + 273) ** 2) * (T + ta + 546); T = .5 * T + .5 * (ta + W / (af * (1.32 * (x / D) ** .25 + hr) + sd * (1.42 * (x / H) ** .25 + hr)))
    return T
def core(v): return 3.2 * (v / 120) ** (np.log(5.6 / 3.2) / np.log(140 / 120))
I2T = MELT[IFU]
def tmax(x):   # the longest opening time the 218 sheet allows at x times the rating
    return np.inf if x < 2.1 else float(np.exp(np.interp(np.log(x), np.log([2.1, 2.75, 4, 10]), np.log([120, 10, 3, .3]))))
def heat(i, r, rated): return i * i * r / (r * rated / 4e6 / 1.9e-8 * rated / 4e6 * 8960 * 385)   # C per second in that winding's copper
def deck(mains, phase, amps, T, fault=""):
    keep = PW._values(mains, 1.0, None, False)
    try: t = N.build(dict(sag=0), supply="xfmr", rails="real")
    finally: PW._restore(keep)
    el = [l for l in t.splitlines() if l.split()[:1] and l.split()[0] in C.SUPPLY]; assert len(el) == len(C.SUPPLY), len(el)
    for a in ("VTA", "VTB"): k = [i for i, l in enumerate(el) if l.startswith(a + " ")][0]; w = el[k].split("SIN(")[1].rstrip(")").split(); el[k] = el[k].split("SIN(")[0] + f"SIN(0 {w[1]} {w[2]} 0 0 {float(w[5]) - 90 + phase:g})"
    d, _ = run(f"* mains side\n.include {N.MODELS}\n" + "\n".join(el) + f"\nRGND gp 0 1m\n{fault}\nBQP vps vns I={amps:g}*min(1,max(0,v(vps,vns)/8-1))\n.options method=gear maxord=2 reltol=1e-4 abstol=1e-9 rshunt=1e12\n.save i(VTA) i(VTB)\n"
               f".tran 10u {T:g} 0 1e-5 uic\n.control\nrun\nlinearize i(VTA) i(VTB)\nwrdata @D@/o.txt i(VTA) i(VTB)\n.endc\n.end\n", "mns")
    t, (a, b) = wr(os.path.join(d, "o.txt"), 2); __import__("shutil").rmtree(d); return t, a, b, (a - b) * NT
if __name__ == "__main__":
    bad = n = 0
    if sys.argv[1] == "on":
        for m in (0.9, 1.0, 1.1):
            for ph in (90, 0):
                with slot.spice_slot(2): t, a, b, p = deck(m, ph, 0.05, 0.5)
                q = [float(np.trapezoid(np.where(t < e, p, 0) ** 2, t)) for e in (0.01, 0.02, 1)]; pk = np.sqrt(2) * 120 * m / RP; mg = pk ** 2 * 0.5 / 120; tot = q[2] + mg; ko = pulses(tot / I2T) < 3000; bad += ko; n += 1
                print(f"  {120 * m:3.0f} V, on at {ph:2d} deg: winding {max(np.abs(a).max(), np.abs(b).max()):6.1f} A peak, primary {np.abs(p).max():5.1f} A; I2t {q[0]:.2f} / {q[1]:.2f} / {q[2]:.2f} A2s; with the magnetizing bound ({pk:.0f} A, {mg:.1f} A2s) {tot:.1f}, {tot / I2T:.0%} of the fuse's {I2T}{'  FAIL' if ko else ''}", flush=True)
    elif sys.argv[1] == "fuses":
        F1, F2 = float(sys.argv[2]), float(sys.argv[3]); rms = lambda x, t, t0: float(np.sqrt(np.mean(x[t > t0] ** 2))); W0 = 2 * RATED ** 2 * RS + (2 * NT * RATED) ** 2 * RP
        def row(ok, s): global bad, n; bad += not ok; n += 1; print(("  ok    " if ok else "  FAIL  ") + s, flush=True)
        t, a, b, p = deck(1.1, 90, 0.05, 0.5); q = max(float(np.trapezoid(x * x, t)) for x in (a, b)); mg = (np.sqrt(2) * 132 / RP) ** 2 / 240; tot = float(np.trapezoid(p * p, t)) + mg
        for ph in (90, 0):
            if ph == 0: t, a, b, p = deck(1.1, 0, 0.05, 0.5); q = max(float(np.trapezoid(x * x, t)) for x in (a, b)); tot = float(np.trapezoid(p * p, t)) + mg
            x1, x2 = tot / MELT[F1], q / MELT[F2]; row(min(pulses(x1), pulses(x2)) >= 3000, f"switch-on, 132 V at {ph} deg: F1 {tot:.1f} A2s with the core's bound, {x1:.0%} of its melting, {pulses(x1):,.0f} times; F2, F3 {q:.1f} A2s, {x2:.0%}, {pulses(x2):,.0f} times")
        import json; J = [json.load(open(f)) if os.path.exists(f) else {} for f in (os.path.join(N_WORK, x) for x in ("worst.json", "worst_playing.json"))]; H = N.src_hash()   # what the search of worst.py found, for this netlist
        def found(loads, pick=lambda r: True):   # held tones: each winding's and the primary's most
            q = [J[0].get(f"{l} 0 1.1", {}) for l in loads]; q = [r for j in q if j.get("src") == H for r in j["rows"] if pick(r)] if all(j.get("src") == H for j in q) else []; return (max(r["wind_a"] for r in q), max(r["prim_a"] for r in q)) if q else None
        def played(clip): q = [j.get(clip, {}) for k, j in J[1].items() if k.split()[0] in ("None", "8") and k.split()[1:3] == ["0", "1.1"]]; return (max(r["wind_a"] for r in q), max(r["prim_a"] for r in q)) if len(q) >= 8 and all(r.get("src") == H for r in q) else None
        for nm, ld, l in (("its speaker or 8 ohm, a tone for ever", ("None", "8"), (.9, .7)), ("4 ohm by mistake, a tone for ever", ("4", "3.2"), (1, 1))):
            q = found(ld); row(q and q[0] <= l[0] * F2 and q[1] <= l[1] * F1, f"{nm}, 132 V: " + (f"each secondary {q[0]:.2f} A rms, {q[0] / F2:.0%} of F2; primary {q[1]:.2f} A, {q[1] / F1:.0%} of F1" if q else "NO RESULT from worst.py for this netlist"))
        for nm, f in (("a bridge diode shorted", "RFLT xa vpr 5m"), ("a reservoir shorted", "RFLT vpr gp 5m")):
            t, a, b, p = deck(1.1, 90, 0.05, 0.3, f); r, w = rms(p, t, 0.2), max(rms(a, t, 0.2), rms(b, t, 0.2)); h = lambda T: max(heat(r, RP, 2 * NT * RATED), heat(w, RS, RATED)) * T; t1, t2 = tmax(r / F1), tmax(w / F2)
            print(f"        {nm}: primary {r:.1f} A, worse secondary {w:.0f} A; by F1 alone open in {t1:.2f} s at the very longest, the hottest winding {h(t1):.0f} C up"); row(h(t2) <= 60, f"{nm}: by F2 or F3 in {t2:.2f} s at the very longest, {h(t2):.0f} C up")
        s1 = 1.5 * F1 / (2 * NT); l1 = ((1.5 * F1) ** 2 * RP + 2 * s1 ** 2 * RS) / W0; s2 = 1.5 * F2; l2 = ((2 * NT * s2) ** 2 * RP + 2 * s2 ** 2 * RS) / W0
        for nm, q, room in (("Red Rocks 12 dB over, without a pause", played("riff"), 10), ("a held chord 12 dB over, without a pause", played("chord"), 10), ("an A chord that never decays", found(("None", "8"), lambda r: r["f"] == "chord"), 10), ("any tone for ever", found(("None", "8")), 0), ("4 ohm by mistake for ever", found(("4", "3.2")), 0)):
            if not q: row(False, f"{nm}: NO RESULT from worst.py for this netlist"); continue
            cu = 2 * q[0] ** 2 * RS + q[1] ** 2 * RP; T = surface(cu + core(132)); W, W2 = (T + k * STEP * (cu + core(132)) / W0 for k in (1, MORE)); lim = 150 if "mistake" in nm else 100
            row(T <= HOLD - room and W2 <= lim, f"{nm}, 132 V: copper {cu:.1f} W of the rated {W0:.1f}, core {core(132):.1f} W: the surface at {T:.1f} C, the winding at {W:.0f}, {W2:.0f} with the assumed step 20 % larger; the cutoff holds {HOLD} ({room} C of room asked)")
        s2 = 1.5 * F2; cu = (2 * NT * s2) ** 2 * RP + 2 * s2 ** 2 * RS; W, W2 = (OPEN + k * STEP * (cu + core(132)) / W0 for k in (1, MORE))
        row(surface(cu) > OPEN and W2 <= 150, f"endless overload, {s2:.1f} A in each secondary, copper {cu / W0:.2f} times the rated: the surface would reach {surface(cu):.0f} C, so the cutoff opens at {OPEN} at the latest, the winding then at {W:.0f} C, {W2:.0f} with the assumed step 20 % larger (150)")
    else:
        for m in (0.9, 1.0, 1.1):
            with slot.spice_slot(2): t, a, b, p = deck(m, 90, float(sys.argv[2]), 1.0)
            k = t > 0.8; r = float(np.sqrt(np.mean(p[k] ** 2))); w = max(float(np.sqrt(np.mean(x[k] ** 2))) for x in (a, b)); ko = r > 0.7 * IFU; bad += ko; n += 1
            print(f"  {120 * m:3.0f} V, {float(sys.argv[2]):.2f} A per rail: each winding {w:.2f} A rms, primary {r:.2f} A rms, {r / IFU:.0%} of the fuse's rating{'  FAIL' if ko else ''}", flush=True)
    print(f"mains_side {sys.argv[1]}: {'FAIL' if bad else 'PASS'}, {bad} of {n} rows"); sys.exit(1 if bad else 0)
