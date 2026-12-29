"""Hum and charge-pulse hash at the speaker from the real supply (SPDX-License-Identifier: AGPL-3.0-or-later), 2026-12-09.
netlist.build(rails="real"): the +22 V JFET rail as built (the charge-pump doubler tap, a behavioral LT3014B with its data-sheet
ripple rejection and 150 uV noise, 100 ohm / 1000 uF) instead of the ideal source, and the power ground (center tap, reservoirs,
C_LOC, taps, regulator returns) on its own node joined to the signal ground by a star wire (10 mOhm + 100 nH). At Gain / Master /
Treble / Bass 10 (Shade 0, Clip 0, Sag 3, Reverb 0), Line output v(po) - v(sk):
  idle: the last 1 s of 3 s of silence (guitar plugged in), real supply with a star ground; the same with the center tap on the
        signal ground (the layout mistake); the ideal-rail netlist (the LM3886's own rails' ripple, there before this check);
  playing: the published lead DI (3.6 s) through the real and the ideal netlists; their difference is what the real rail adds.
Each: 60 / 120 / 180 Hz (rms), the harmonics of 60 Hz above 180 Hz to 20 kHz (the charge pulses' hash), the whole 20 Hz - 20 kHz
residue flat and A-weighted, against the amp's idle noise floor at the same knobs (verify/noise.py, ngspice .noise). Pass: the
hum and hash raise the noise floor by at most 1 dB (flat and A-weighted). The LT3014B's own noise (150 uV rms, 10 Hz - 100 kHz,
taken as white) is added to the floor through the rail's small-signal transfer to the speaker (ngspice .ac with the JFET rail
driven, the 100 ohm / 1000 uF filter in front): the "floor with the LDO" row. Writes work/supply_hum.json.
    supply_hum.py lines [KNOBS JSON ...]   (2026-12-25) nothing playing: every multiple of 60 Hz to 1020 Hz at the speaker, dBV rms, beside the hiss (verify/noise.py) in the third octave it lies in; at the
                                           defaults and at Gain 10 / Master 10. The supply's own hum only: what the pickup or the wiring catches is not in it. Writes work/supply_hum_lines.json.
    supply_hum.py heard FILE.json ...      such tables again, with the threshold of hearing: how loud each line is 1 m from a speaker that gives 100 dB at 1 W, and how far that is over the threshold. A line COUNTS only
                                           if it is within 10 dB of the hiss in its third octave AND within 10 dB of the threshold. No simulation."""
import sys, os, json, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE)); sys.path.insert(0, os.path.join(ROOT, "tools")); sys.path.insert(0, os.path.dirname(HERE)); sys.path.insert(0, HERE)
import tran, di, paths, noise as NZ
SR = 48000; KN = {"gain": 10, "master": 10, "treble": 10, "bass": 10, "shade": 0, "clip": 0, "sag": 3, "reverb": 0}
def spectrum(y):
    w = np.hanning(len(y)); Y = np.fft.rfft(y * w) / (np.sum(w) / 2); f = np.fft.rfftfreq(len(y), 1 / SR)
    return f, np.abs(Y) / np.sqrt(2)          # rms per bin for a sinusoid
def tone(f, A, f0, bw=3.0): m = np.abs(f - f0) <= bw; return float(np.sqrt(np.sum(A[m] ** 2) / 1.5))   # (Hann: 1.5 bins' energy)
def band_rms(y, aw=False):
    Y = np.fft.rfft(y); f = np.fft.rfftfreq(len(y), 1 / SR); m = (f >= 20) & (f <= 20000); g = np.ones_like(f)
    if aw: g = 10 ** (NZ.aweight_db(np.maximum(f, 1)) / 20)
    return float(np.sqrt(2 * np.sum(np.abs(Y[m] * g[m]) ** 2)) / len(y))
def table(y):
    f, A = spectrum(y); h = [tone(f, A, 60 * k) for k in range(1, 334)]
    return {"60": h[0], "120": h[1], "180": h[2], "hash_above_180": float(np.sqrt(np.sum(np.square(h[3:])))), "flat": band_rms(y), "A": band_rms(y, True)}
def dbv(v): return round(20 * np.log10(max(v, 1e-12)), 1)
def ldo_noise():
    """the LT3014B's noise at the speaker, V rms 20 Hz - 20 kHz (flat, A): its 150 uV over 10 Hz - 100 kHz as a white density,
    through the 100 ohm / 1000 uF filter and the JFET rail's transfer to v(po, sk)"""
    import netlist as N, design as D; from spice import run as srun, wr
    t = N.build(KN, supply="dc").replace("VEMF emf 0 DC 0 AC 1", "VEMF emf 0 DC 0").replace(f"VJ vj 0 {D.VJ}", f"VJ vj 0 DC {D.VJ} AC 1")
    d, o = srun(t + ".ac dec 40 20 20k\n.control\nrun\nwrdata @D@/h.txt vm(po,sk)\n.endc\n.end\n", "ldoac")
    f, (h,) = wr(d + "/h.txt", 1); rr, cc = D.VJ_RC; fc = 1 / (2 * np.pi * rr * cc)
    s2 = (150e-6 / np.sqrt(100e3 - 10)) ** 2 / (1 + (f / fc) ** 2) * h ** 2; w = 10 ** (NZ.aweight_db(f) / 10)
    return float(np.sqrt(np.trapezoid(s2, f))), float(np.sqrt(np.trapezoid(s2 * w, f))), f, h
def run(emf, kn=None, probes=("po", "sk"), **bk):
    r = tran.run_segment(emf, KN if kn is None else kn, probes=probes, tag="hum", nice=10, build_kw=bk, keep=True)
    if len(r["po"]) < len(emf): raise RuntimeError(f"ngspice stopped early ({len(r['po'])} of {len(emf)}): {r['_dir']}")
    import shutil; shutil.rmtree(r["_dir"], ignore_errors=True); return r
# Threshold of hearing for pure tones, free field, dB SPL: ISO 226:2003 Table 1, T_f (from ISO 389-7), read from two published implementations that agree (IoSR MatlabToolbox iso226.m; crackedbassoon.com).
TF = ((20, 78.5), (25, 68.7), (31.5, 59.5), (40, 51.1), (50, 44.0), (63, 37.5), (80, 31.5), (100, 26.5), (125, 22.1), (160, 17.9), (200, 14.4), (250, 11.4), (315, 8.6), (400, 6.2), (500, 4.4), (630, 3.0), (800, 2.2), (1000, 2.4), (1250, 3.5))
SENS = 100.0   # dB SPL at 1 W (2.83 V into 8 ohm), 1 m, flat: louder than the reference speaker (Jensen's sheet: C12N 8 ohm, 97.7 dB), and a cabinet gives less than this at 60 Hz
NEAR = 10.0
# +-15 V regulators' ripple rejection at 120 Hz (no ADJ capacitor): TI LM317 (10 V out) 57 dB, onsemi LM337 (10 V out) 60 dB; at 15 V out 3.5 dB less.
REJ15 = dict(p=57 - 20 * np.log10(1.5), n=60 - 20 * np.log10(1.5))
def spl(dbv_): return dbv_ - 10 * np.log10(8.0) + SENS
def threshold(h): return float(np.interp(np.log(h), np.log([f for f, _ in TF]), [v for _, v in TF]))
def heard(files):
    n = c = 0
    for p in files:
        for nm, o in json.load(open(p)).items():
            print(f"{nm}   {o['stamp']}\n  line Hz | dBV | over the hiss, dB | dB SPL at 1 m | threshold, dB SPL | over the threshold, dB | counts")
            for h, v, _, _, d in o["rows"]:
                s, th = spl(v), threshold(h); k = d >= -NEAR and s - th >= -NEAR; n += 1; c += k; print(f"  {h} | {v} | {d} | {s:.1f} | {th:.1f} | {s - th:.1f} | {'YES' if k else 'no'}")
            if "rows_15v_minus10db" in o:
                c10 = sum(1 for h, v, _, _, d in o["rows_15v_minus10db"] if d >= -NEAR and spl(v) - threshold(h) >= -NEAR)
                print(f"  (with +-15 V regulator rejection 10 dB worse than typical: {c10} of {len(o['rows_15v_minus10db'])} count)")
    print(f"supply_hum heard: {c} of {n} lines count")
def rails15_transfer(kn, H):
    """small-signal transfer |v(po,sk) / v(vp15)| and |v(po,sk) / v(vn15)| at harmonics H (ngspice .ac)"""
    from spice import run as srun, wr, N
    g = {}
    for k, c in (("vpr", "VP15 vp15 0 15.0"), ("vnr", "VN15 vn15 0 -15.0")):
        t = N.build(kn, source="jack", supply="dc")
        assert t.count(c) == 1 and t.count("VJACK jk 0 DC 0 AC 1") == 1
        t = t.replace("VJACK jk 0 DC 0 AC 1", "VJACK jk 0 DC 0").replace(c, c + " AC 1")
        d, _ = srun(t + "\n.ac dec 60 20 2k\n.control\nrun\nwrdata @D@/a.txt vm(po,sk)\n.endc\n.end\n", "h15")
        f, (y,) = wr(d + "/a.txt", 1); g[k] = np.interp(H, f, y)
    return g
def lines(sets):
    import design as D; out = {}
    H = [60 * k for k in range(1, 18)]
    for kn in sets:
        f, dens, nf, na = NZ.noise(kn)
        r = run(np.zeros(int(3.0 * SR)), kn, probes=("po", "sk", "vpr", "vnr"), rails="real")
        cut = slice(-int(1.05 * SR), -int(0.05 * SR))
        y = (r["po"] - r["sk"])[cut]; F, A = spectrum(y); A[F < 5] = 0
        rip = {}
        for k in ("vpr", "vnr"):
            Fv, Av = spectrum(r[k][cut] - r[k][cut].mean()); rip[k] = [tone(Fv, Av, h) for h in H]
        g15 = rails15_transfer(kn, H)
        ff = np.geomspace(20, 20000, 20001); dd = np.interp(np.log(ff), np.log(f), dens ** 2); rows = []; rows10 = []
        for i, h in enumerate(H):
            c = 1000 * 2 ** (round(3 * np.log2(h / 1000)) / 3); m = (ff >= c * 2 ** (-1 / 6)) & (ff < c * 2 ** (1 / 6)); hiss = float(np.sqrt(np.trapezoid(dd[m], ff[m])))
            a = tone(F, A, h)
            b0 = sum(rip[k][i] * 10 ** (-REJ15[q] / 20) * g15[k][i] for k, q in (("vpr", "p"), ("vnr", "n")))
            b10 = sum(rip[k][i] * 10 ** (-(REJ15[q] - 10) / 20) * g15[k][i] for k, q in (("vpr", "p"), ("vnr", "n")))
            rows.append((h, dbv(a + b0), round(c), dbv(hiss), round(dbv(a + b0) - dbv(hiss), 1)))
            rows10.append((h, dbv(a + b10), round(c), dbv(hiss), round(dbv(a + b10) - dbv(hiss), 1)))
        nm = json.dumps(kn) if kn else "defaults " + json.dumps(D.DEFAULTS)
        al = float(np.sqrt(sum((10 ** (x[1] / 20)) ** 2 for x in rows))); aw = float(np.sqrt(sum((10 ** ((x[1] + NZ.aweight_db(np.array(float(x[0])))) / 20)) ** 2 for x in rows)))
        out[nm] = dict(rows=rows, rows_15v_minus10db=rows10, stamp=r["_stamp"])
        print(f"{nm}: lines together (incl. +-15 V ripple, worst phase) {dbv(al)} dBV, {dbv(aw)} dBV(A); hiss 20 Hz to 20 kHz {dbv(nf)} dBV, {dbv(na)} dBV(A)   {r['_stamp']}")
        print("  line Hz | dBV | third octave Hz | hiss in it, dBV | line over hiss, dB"); [print("  " + " | ".join(str(v) for v in x)) for x in rows]; sys.stdout.flush()
        os.makedirs(os.path.join(ROOT, "work"), exist_ok=True)
        json.dump(out, open(os.path.join(ROOT, "work", "supply_hum_lines.json"), "w"), indent=1)
if __name__ == "__main__" and sys.argv[1:2] == ["heard"]: heard(sys.argv[2:]); sys.exit(0)
if __name__ == "__main__" and sys.argv[1:2] == ["lines"]:
    lines([json.loads(a) for a in sys.argv[2:]] or [{}, {"gain": 10, "master": 10}]); sys.exit(0)
if __name__ == "__main__":
    f, s, nflat, naw = NZ.noise(KN, rails="ideal"); floor = {"flat": float(nflat), "A": float(naw)}
    print("noise floor", {k: dbv(v) for k, v in floor.items()}, flush=True)
    lf, la, fh, hh = ldo_noise(); floor0 = dict(floor); floor = {"flat": float(np.hypot(floor["flat"], lf)), "A": float(np.hypot(floor["A"], la))}
    print("LT3014B noise at the speaker", dbv(lf), "flat", dbv(la), "A; rail-to-speaker gain at 100 Hz / 1 kHz",
          dbv(float(np.interp(100, fh, hh))), dbv(float(np.interp(1000, fh, hh))), "dB; floor with the LDO", {k: dbv(v) for k, v in floor.items()}, flush=True)
    out = {"knobs": KN, "floor_dbv_amp": {k: dbv(v) for k, v in floor0.items()}, "ldo_noise_dbv": {"flat": dbv(lf), "A": dbv(la)},
           "ldo_floor_rise_db": {k: round(20 * np.log10(floor[k] / floor0[k]), 2) for k in floor}, "floor_dbv": {k: dbv(v) for k, v in floor.items()}, "cases": {}}
    idle = np.zeros(int(3.0 * SR))   # (the doubler starts cold and levels off by ~1.5 s; the last 1 s is read)
    J = os.path.join(ROOT, "work", "supply_hum.json"); prev = json.load(open(J))["cases"] if os.path.exists(J) else {}
    for nm, bk in (("idle, real rail, star ground", dict(rails="real")), ("idle, real rail, center tap on the signal ground", dict(rails="real", ground="ct_on_signal")),
                   ("idle, ideal rails (baseline)", {})):
        if nm in prev: out["cases"][nm] = prev[nm]; print(nm, "(kept)", prev[nm], flush=True); continue
        r = run(idle, **bk); y = (r["po"] - r["sk"])[-int(1.05 * SR):-int(0.05 * SR)]; t = table(y)   # (the decimator's edge: the last 50 ms out)
        rise = {k: round(10 * np.log10(1 + (t[k] / floor[k]) ** 2), 2) for k in ("flat", "A")}
        out["cases"][nm] = dict({k: dbv(v) for k, v in t.items()}, floor_rise_db=rise); print(nm, out["cases"][nm], flush=True)
        json.dump(out, open(J, "w"), indent=1)
    x = di.load_di(paths.di_file(paths.PUZZLE), 17.4, 3.6) * 1.6
    x[:4800] *= np.linspace(0, 1, 4800); emf = di.emf_from_jack(np.concatenate([np.zeros(2 * SR), x]))   # (2 s for the doubler)
    yr = run(emf, rails="real"); yi = run(emf)
    a, b = int(2.2 * SR), len(emf) - int(0.05 * SR); d = (yr["po"] - yr["sk"])[a:b] - (yi["po"] - yi["sk"])[a:b]; sig = (yi["po"] - yi["sk"])[a:b]
    t = table(d); rise = {k: round(10 * np.log10(1 + (t[k] / floor[k]) ** 2), 2) for k in ("flat", "A")}
    out["cases"]["playing, real minus ideal"] = dict({k: dbv(v) for k, v in t.items()}, floor_rise_db=rise, signal_flat_dbv=dbv(band_rms(sig)))
    print("playing, real minus ideal", out["cases"]["playing, real minus ideal"], flush=True)
    ok = all(v <= 1.0 for v in out["ldo_floor_rise_db"].values()) and all(c["floor_rise_db"]["flat"] <= 1.0 and c["floor_rise_db"]["A"] <= 1.0 for n, c in out["cases"].items() if "center tap" not in n and "baseline" not in n)
    out["pass"] = ok; json.dump(out, open(os.path.join(ROOT, "work", "supply_hum.json"), "w"), indent=1)
    print("PASS" if ok else "FAIL", "(the real rail's hum and hash raise the idle noise floor by <= 1 dB, idle and while playing; star ground)")
