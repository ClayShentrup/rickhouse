"""Clean and largest power, as a range (SPDX-License-Identifier: AGPL-3.0-or-later), 2026-12-24: the LM3886 stage with its feedback, output coil and load, and the supply that feeds it (transformer,
bridge, reservoirs, Sag), all lines taken from the registered deck; the chip's + input driven by a sine that steps up in level.
  low   108 V and the chip's guaranteed dropout (SNAS091C: 2.0 V up, 3.0 V down at 100 mA; the card's own output resistance adds the current's part)
  typ   120 V and the typical dropout (1.6 / 2.5 V, the design's card)
  high  132 V and the typical dropout: the most a speaker can be given
Clean: the largest step whose distortion at the load is under 1 % (and 0.1 %). Largest: the chip driven far past that, a flat-topped wave (what a speaker's rating has to carry).
Chip: the largest mean dissipation of the LM3886 over the steps (its rails' power less what it delivers), and the level it is at: what the heatsink has to carry.
A 4 ohm load is not meant to be used: its rows show what one connected by mistake does to the chip (guaranteed current limit 7 A).
    cleanpower.py [low typ high] [--loads '[8, null, 4]'] [--f '[1000]'] [--sags '[0, 1]'] [--levels '[1.5, 2.2]']      (levels: V peak at the chip's + input)"""
import json, os, sys, re, tempfile, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from spice import run, wr, N, D
import power as PW, slot, di, tran, ngrun
STAGE = ("XPA", "RPF", "RPG", "CPG", "RZ", "CZ", "VISPK", "LOUT", "RLDC", "ROUT", "RSRE", "LSL1", "LSL2", "RSL2", "RSES", "LSES", "CSES", "RSNS")
SUPPLY = ("VTA", "VTB", "RWA", "RWB", "DB1", "DB2", "DB3", "DB4", "CRESP", "CRESN", "CJTP", "DJTA", "DJTB", "RJTAP", "CJTAP", "IREGJ", "IREGP", "IREGN", "RSAGP", "RSAGN", "CLOCP", "CLOCN", "RGW", "LGW")
CASES = dict(low=(0.9, (2.0, 3.0)), typ=(1.0, None), high=(1.1, None)); LV = np.r_[np.arange(0.40, 2.50, 0.05), 4.0]; TS = 0.25
def elements(mains, drop, sag, load):
    """the stage's and the supply's lines out of the deck, the chip's supply currents through VAP and VAN; the chip's card; Sag's ohms per rail"""
    keep = PW._values(mains, 1.0, None, False)
    try: t = N.build(dict(sag=sag), supply="xfmr", rails="real")
    finally: PW._restore(keep)
    if load: t = PW._load(t, load)
    el = [l for l in t.splitlines() if l.split()[:1] and l.split()[0] in STAGE + SUPPLY]; got = {l.split()[0] for l in el}; miss = set(STAGE + SUPPLY) - got; assert miss <= {"LSL1", "LSL2", "RSL2", "RSES", "LSES", "CSES"} and bool(miss) == bool(load), miss
    card = ""
    if drop:
        b = re.search(r"^\.subckt LM3886 .*?^\.ends", open(N.MODELS).read(), re.S | re.M).group(0); assert b.count("dhi=1.6 dlo=2.5") == 1
        card = b.replace("subckt LM3886 ", "subckt LM3886_DROP ").replace("dhi=1.6 dlo=2.5", f"dhi={drop[0]:g} dlo={drop[1]:g}"); el = N.swap(el, r"\bLM3886$", "LM3886_DROP")
    a = [k for k, l in enumerate(el) if l.startswith("XPA ")]; assert len(a) == 1; w0 = el[a[0]]; el[a[0]] = w0.replace(" vps vns ", " vpsa vnsa ") + "\nVAP vps vpsa 0\nVAN vnsa vns 0"; assert " vpsa vnsa " in el[a[0]]
    return el, card, float([l for l in el if l.startswith("RSAGP ")][0].split()[3])
LAST = [None]
# The LM3886's output devices, SNAS091C, typical. Fig. 11: watts allowed at 25, 75 and 125 C of case, for 1 and 10 ms (read by eye). Fig. 4, Safe Area at 25 C: the watts at each voltage (traced from the sheet's bitmap)
FIG11 = {1e-3: (140, 105, 81), 1e-2: (90, 70, 51)}; FIG4V = (35, 38, 41, 45, 48, 51, 55, 58, 61, 65, 69)
FIG4 = {1e-3: (143, 138, 136, 135, 135, 133, 129, 126, 124, 120, 117), 1e-2: (116, 113, 109, 104, 99, 95, 88, 83, 78, 69, 63)}
def soa(T, u): return np.minimum(1, np.interp(u, FIG4V, FIG4[T]) / FIG11[T][0])   # the share of Fig. 11 left at u volts across the device, over a stretch of T s; never over 1
def play(w, sr, mains, sag, load, t0, ohms=None, cloc=None, wave=False, front=None, lift=0, extra=(), windows=()):
    """the stage and its supply with the waveform w at the chip's + input (playpower.py): means from t0 on. ohms, cloc: another Sag resistance per rail, another capacitor after it;
    wave: the waveforms at sr instead (speaker, + rail, the chip's internal output, its upper and lower limit: the sagging rails less dropout);
    front: (node, lines) = drive that node instead, with the deck's lines from there to the chip (sagfast.py); lift: the chip's limits that many volts past its rails; extra: more nodes, their waveforms at the end;
    windows: [(from, to), ...] = the means of each of these stretches, the windings and the primary included (worst.py)"""
    el, card, RS = elements(mains, (-lift, -lift) if lift else None, sag, load); RS = ohms or RS
    if ohms: el = N.swap(el, r"^(RSAG[PN] .*) \S+$", rf"\g<1> {ohms:g}", 2)
    if cloc: el = N.swap(el, r"^(CLOC[PN] .*) \S+$", rf"\g<1> {cloc:g}", 2)
    drive, fl = front or ("pinp", ""); extra = ("i(VTA)", "i(VTB)") if windows else extra; xt = "".join(f" {n}" if "(" in n else f" v({n})" for n in extra); src = tempfile.mkstemp(suffix=".txt")[1]; di.write_source(src, w, sr); T = len(w) / sr
    sets = [tran.SOLVERS["gear"], tran.SOLVERS["robust"], tran.SOLVERS["gear"].replace("1e-3", "2e-3")]; sets.sort(key=lambda o: o != LAST[0])
    for opt in sets + [None]:   # the solver's own sets, the next one if a run stops short; the one that finished last comes first
      if opt is None: raise RuntimeError("no solver set finishes")
      full, opt = opt, opt.replace("interp ", "")
      try: d, _ = run(f"* playing\n.include {N.MODELS}\n{card}\n" + "\n".join(el) + f"\n{fl}\nAPL %v([{drive}]) plsrc\n.model plsrc filesource (file=\"{src}\" amploffset=[0] amplscale=[1] timeoffset=0 timescale=1 timerelative=false amplstep=false)\nRPL {drive} 0 1meg\n{opt}\n"
               f".save v(po) v(spj) v(sk) v(vps) v(vns) i(VISPK) i(VAP) i(VAN) v(vpr) v(xpa.x1.y) v(xpa.x1.t) v(xpa.x1.b){xt}\n.tran 2e-5 {T:.6g} 0 1e-5\n.control\nrun\nlinearize v(po) v(spj) v(sk) v(vps) v(vns) i(VISPK) i(VAP) i(VAN) v(vpr) v(xpa.x1.y) v(xpa.x1.t) v(xpa.x1.b){xt}\nwrdata @D@/o.txt v(spj) v(sk) v(vps) v(vns) i(VISPK) v(po) i(VAP) i(VAN) v(vpr) v(xpa.x1.y) v(xpa.x1.t) v(xpa.x1.b){xt}\n.endc\n.end\n", "plp"); LAST[0] = full; break
      except ngrun.NgRunError as e: print("   (a run stopped short: " + str(e).split("abort marker")[-1][:120] + ")", flush=True)
    t, q = wr(os.path.join(d, "o.txt"), 12 + len(extra)); X = q[12:]; q = q[:12]; __import__("shutil").rmtree(d); os.remove(src)
    if windows:
        o = []
        for t0, t1 in windows:
            m = (t > t0) & (t <= t1); a, b, vp, vn, i, po, ip, im = (x[m] for x in q[:8]); wa, wb = (x[m] for x in X); r = lambda x: float(np.sqrt(np.mean(x ** 2))); dt = float(np.median(np.diff(t[m]))); mv = lambda T: max(float(np.convolve(p, np.ones(int(T / dt)) / int(T / dt), "valid").max()) for p in ((vp - po) * ip, (po - vn) * im))   # the hotter output device
            def eq(T):   # its power in the worst such stretch, raised by what the LM3886's Fig. 4 takes off at the voltage across it in that stretch (weighted by the power)
                n = int(T / dt); k = np.ones(n) / n; o_ = []
                for v, j in ((vp - po, ip), (po - vn, im)): p = np.convolve(v * j, k, "valid"); u = np.convolve(v * v * j, k, "valid") / np.maximum(p, 1e-6); o_.append(float((p / soa(T, u)).max()))
                return max(o_)
            o.append(dict(load_w=float(np.mean((a - b) * i)), i_rms=r(i), i_pk=float(np.abs(i).max()), chip_w=float(np.mean(vp * ip - vn * im - po * (ip - im))), wind_a=max(r(wa), r(wb)), prim_a=r(wa - wb) / 6, sense_w=0.22 * r(i) ** 2, dev1_w=mv(1e-3), dev10_w=mv(1e-2), dev1_eq=eq(1e-3), dev10_eq=eq(1e-2), rail=float(min(vp.min(), -vn.max()))))
        return o
    if wave: g = np.arange(int(t[-1] * sr)) / sr; return (np.interp(g, t, q[0] - q[1]), np.interp(g, t, q[2]), np.interp(g, t, q[9]), np.interp(g, t, q[10]), np.interp(g, t, q[11])) + tuple(np.interp(g, t, z) for z in X)
    m = t > t0; a, b, vp, vn, i, po, ip, im, rp, _, _, _ = (x[m] for x in q); i2 = float(np.mean(i ** 2)); return dict(load_w=float(np.mean((a - b) * i)),
        coil_w=6.05 * i2, i_rms=i2 ** 0.5, i_pk=float(np.abs(i).max()), chip_w=float(np.mean(vp * ip - vn * im - po * (ip - im))), rheo_a=float(np.sqrt(np.mean(((rp - vp) / RS) ** 2))))
def bench(mains, drop, sag, load, f):
    el, card, RS = elements(mains, drop, sag, load); T = TS * len(LV); w = "0 " + " ".join(f"{k * TS + 0.03:.6g} {a:.4g} {(k + 1) * TS + 0.0299:.6g} {a:.4g}" for k, a in enumerate(LV))
    d, _ = run(f"* clean power\n.include {N.MODELS}\n{card}\n" + "\n".join(el) + f"\nVAM am 0 PWL(0 0 0.02 0 {w[2:]})\nBIN pinp 0 V=v(am)*sin({2 * np.pi * f:.10g}*time)\n.options method=gear maxord=2 reltol=5e-4 abstol=1e-9 vntol=2e-6 itl4=300 gmin=1e-10 rshunt=1e12\n"
               f".save v(po) v(spj) v(sk) v(vps) v(vns) i(VISPK) i(VAP) i(VAN) i(VTA) i(VTB) v(vpr)\n.tran 5u {T:.6g} 0 1e-5\n.control\nrun\nlinearize v(po) v(spj) v(sk) v(vps) v(vns) i(VISPK) i(VAP) i(VAN) i(VTA) i(VTB) v(vpr)\nwrdata @D@/o.txt v(spj) v(sk) v(vps) v(vns) i(VISPK) v(po) i(VAP) i(VAN) i(VTA) i(VTB) v(vpr)\n.endc\n.end\n", "clp")
    t, (a, b, vp, vn, i, po, ip, im, ta, tb, rp) = wr(os.path.join(d, "o.txt"), 11); __import__("shutil").rmtree(d); y = a - b; o = []
    n = max(int(0.1 * f), 4)
    for k, lv in enumerate(LV):
        e = (k + 1) * TS - 2e-3; m = (t > e - n / f) & (t <= e); K = np.arange(1, 21); A = np.c_[np.cos(2 * np.pi * f * np.outer(t[m], K)), np.sin(2 * np.pi * f * np.outer(t[m], K)), np.ones(m.sum())]
        q = np.linalg.lstsq(A, y[m], rcond=None)[0]; h = np.hypot(q[:20], q[20:40]); o.append((lv, 100 * np.sqrt((h[1:] ** 2).sum()) / h[0], float(np.mean(y[m] * i[m])), float(np.sqrt(np.mean(y[m] ** 2))), float(vp[m].min()), float(-vn[m].max()), float(np.mean(vp[m] * ip[m] - vn[m] * im[m] - po[m] * (ip[m] - im[m]))), float(np.abs(i[m]).max()), float(np.sqrt(np.mean(i[m] ** 2))),
                  float(np.sqrt(max(np.mean(ta[m] ** 2), np.mean(tb[m] ** 2)))), float(max(np.abs(ip[m].mean()), np.abs(im[m].mean())) / 2), float(np.ptp(rp[m])), float(np.sqrt(np.mean(((rp - vp)[m] / RS) ** 2)))))
    return o
if __name__ == "__main__":
    print("sine at the chip; W into the load at under 0.1 % / under 1 % THD; the most it gives, driven four volts deep; the chip's rails there")
    arg = lambda n, d: json.loads(sys.argv[sys.argv.index(n) + 1]) if n in sys.argv else d; sags = arg("--sags", (0, 10)); fs = arg("--f", (1000, 82.41, 350)); lds = arg("--loads", (8, None, 4)); LV = arg("--levels", LV)
    for c in [a for a in sys.argv[1:] if a in CASES] or CASES:
        for load in lds:
            ln = f"{load} ohm" if load else "its speaker"
            for f in fs:
                if load and f == 350: continue   # the speaker's own least impedance is near there; a resistor has none
                for sag in sags:
                    with slot.spice_slot(2): o = bench(*CASES[c], sag, load, f)
                    q = [max([r for r in o[:-1] if r[1] < x], key=lambda r: r[0], default=None) for x in (0.1, 1.0)]; z = o[-1]
                    print(f"  {c:4s} {ln:11s} {f:6.0f} Hz Sag {sag:4g}: " + " / ".join("none" if r is None else f"{r[2]:5.1f}" for r in q) + f" W ({'none' if q[1] is None else format(q[1][3], '.1f')} V rms); most {z[2]:5.1f} W, {z[3]:.1f} V rms, rails +{z[4]:.1f} / -{z[5]:.1f} V; chip at most {max(r[6] for r in o):.1f} W (step {max(o, key=lambda r: r[6])[0]:.2f}), {max(r[7] for r in o):.1f} A peak\n"
                          f"       most of all steps: load {max(r[8] for r in o):.2f} A rms (sense resistor {0.22 * max(r[8] for r in o) ** 2:.2f} W), each winding {max(r[9] for r in o):.2f} A rms, each bridge diode {max(r[10] for r in o):.2f} A average, reservoir {max(r[11] for r in o):.1f} V p-p, Sag rheostat {max(r[12] for r in o):.2f} A rms", flush=True)
