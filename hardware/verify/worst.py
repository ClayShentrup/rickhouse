"""Each stress at its own worst setting (SPDX-License-Identifier: AGPL-3.0-or-later), 2026-12-24: the chip's heat, a winding's current, the primary's (F1), the speaker's power, the current that Sag reads.
"All at 10" need not be the worst: a tone control turned down can leave more at the chip. So the search does not go over knobs at all. The preamp only decides what the mixer's output does, and that never exceeds
the op-amp's own limit, A volts; the bench takes over there (Master 10, the driver pair, the chip, output network, load, transformer supply). Held tones at every level up to A, as a sine and as a square-like wave, over frequency,
cover every setting of the preamp from above. `knobs` then plays the whole amp at real settings, tone controls at 0 and 10, to see how near they come; `playing` does it with the recorded DIs.
    worst.py tones [--load null|8|4] [--sag 0] [--mains 1.1] [--freqs [...]]      -> work/worst.json (kept per case)
    worst.py rec [T B ...]                              the loudest second of Red Rocks and a held chord, both 12 dB over, at Gain 10 with Treble T and Bass B, as far as the mixer -> work/worst_T_B.npz
    worst.py playing [--load ...] [--sag 0] [--mains 1.1]   those recordings through the bench: what a night of the hardest playing asks for
    worst.py knobs TREBLE BASS [--load ...] [--sag 0] [--mains 1.1]   the whole amp, Gain 10, Master 10, on its transformer supply: held tones from the guitar -> work/worst_knobs.json, beside the bench's most
    worst.py report
    worst.py verdict                                    all of it against the limits: die at most 140 C (40 C air, mica in), playing 12 dB over at 132 V: winding at most 100 C, surface 10 C under what the cutoff holds, F1 70 %, F2 90 %;
                                                        either output device over 1 and 10 ms: 20 % under the LM3886 sheet's Fig. 11 at the case's temperature, times Fig. 4's fall at the voltage really across the device, playing;
                                                        4 ohm by mistake: the same playing leaves the cutoff closed; a tone for ever may open it, the winding then at most 150 C, F2 and F3 at most 100 % of their rating"""
import json, os, sys, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [HERE]
import sagfast as S, cleanpower as C, playpower as PP, slot, tran, di, design as D, netlist as N
SR, OUT = S.SR, os.path.join(S.ROOT, "work", "worst.json"); FREQS = [82.41, 110, 165, 220, 300, 400, 700, "chord"]; AMAJ = (110, 164.81, 220, 277.18, 329.63)   # an A chord that never decays, beside the single tones; LEVELS = [0.03, 0.06, 0.11, 0.2, 0.4, 1.0]; D1, D0 = 0.36, 0.2; Q = ("chip_w", "wind_a", "prim_a", "load_w", "i_rms")
hz = lambda r: 'an A chord' if r['f'] == 'chord' else f"{r['f']:g} Hz"
arg = lambda n, d: json.loads(sys.argv[sys.argv.index(n) + 1]) if n in sys.argv else d
OUTP = os.path.join(S.ROOT, "work", "worst_playing.json"); F1, F2 = 6.3, 4.0; FOUR = ("4", "3.2")   # 3.2: the lowest impedance of a 4 ohm speaker, by mistake
def verdict():
    av, sys.argv = sys.argv, sys.argv[:1]; import mains_side as M; sys.argv = av; bad = n = 0
    J0, JOINT = 0.4, 0.8   # C/W, tab to heatsink: the sheet's figure for mica and compound, and what the rows are judged at: twice that, because the guide asks for no measurement of the joint
    die = lambda P, j=JOINT: 40 + P * (1.0 + j + float(np.interp(P, [15, 27.5, 40, 60], [1.05, 0.92, 0.83, 0.77]))); SPK = lambda T: [float(np.interp(T, [25, 75, 125], C.FIG11[w])) for w in (1e-3, 1e-2)]   # W, SNAS091C Fig. 11; the voltage's share (Fig. 4) is in dev1_eq and dev10_eq
    W0 = 2 * M.RATED ** 2 * M.RS + (2 * M.NT * M.RATED) ** 2 * M.RP; HOLD, OPEN = 79, 94   # heatsink: DESIGN.md, Alutronic PR 163, 100 mm
    def row(ok, s): nonlocal bad, n; bad += not ok; n += 1; print(("  ok    " if ok else "  FAIL  ") + s, flush=True)
    def warm(r, m): cu = 2 * r["wind_a"] ** 2 * M.RS + r["prim_a"] ** 2 * M.RP; h = cu + M.core(120 * m); T = M.surface(h); return h, T, T + M.MORE * M.STEP * h / W0   # the core's heat leaves through the winding too; the assumed step 20 % larger
    name = lambda ld: "its speaker" if ld == "None" else ld + " ohm"; top = lambda rows, k: max(rows, key=lambda r: r[k])
    print(f"netlist {N.src_hash()}; the chip's joint to the heatsink at {JOINT} C/W, twice the {J0} of mica and compound"); poor = []
    for k, j in json.load(open(OUT)).items():
        if j.get("src") != N.src_hash(): row(False, f"tones, {k}: NO RESULT for this netlist"); continue
        ld, sag, m = k.split(); at = f"{name(ld)}, Sag {sag}, {120 * float(m):.0f} V"; w = lambda r: f"{hz(r)}, {'square-like' if r['square'] else 'as it is'}, {r['level'] * j['A']:.1f} V at the mixer"; r = top(j["rows"], "chip_w"); T = die(r["chip_w"])
        s = f"tones, {at}: chip {r['chip_w']:.1f} W, die {T:.0f} C ({w(r)})"; (row(T <= 140, s), poor.append((JOINT + (140 - T) / r["chip_w"], "die, " + at))) if ld not in FOUR else print("        " + s + "; the chip's own thermal shutdown is what holds here")
        r = top(j["rows"], "wind_a"); p = top(j["rows"], "prim_a"); cu, T, W = warm(dict(wind_a=r["wind_a"], prim_a=p["prim_a"]), float(m)); f1, f2 = p["prim_a"] / F1, r["wind_a"] / F2; lim = (1, 1) if ld in FOUR else (.7, .9)
        row(f1 <= lim[0] and f2 <= lim[1], f"tones, {at}: each winding {r['wind_a']:.2f} A rms, {f2:.0%} of F2; primary {p['prim_a']:.2f} A, {f1:.0%} of F1 ({w(r)})"); W = min(W, OPEN + M.MORE * M.STEP * cu / W0)
        row(W <= 150, f"tones, {at}, for ever: surface {T:.0f} C, {'the cutoff may open' if T > HOLD else 'the cutoff stays closed'}; winding {W:.0f} C at most")
    for k, j in (json.load(open(OUTP)) if os.path.exists(OUTP) else {}).items():
        ld, sag, m, t, b = k.split()
        for c, r in j.items():
            if r.get("src") != N.src_hash(): row(False, f"{c}, {k}: NO RESULT for this netlist"); continue
            cu, T, W = warm(r, float(m)); s = f"{c} +12 dB without a pause, {name(ld)}, Sag {sag}, {120 * float(m):.0f} V, Treble {t} Bass {b}: chip {r['chip_w']:.1f} W, die {die(r['chip_w']):.0f} C; surface {T:.0f} C, winding {W:.0f} C; speaker {r['load_w']:.1f} W"
            if ld not in FOUR and "dev1_w" in r: Tc = die(r["chip_w"]) - r["chip_w"]; a, b2 = (.8 * q for q in SPK(Tc)); poor.append((max((x for x in np.arange(0, 6, .05) if all(e <= .8 * q for e, q in zip((r["dev1_eq"], r["dev10_eq"]), SPK(die(r["chip_w"], x) - r["chip_w"])))), default=0), f"output device, {c}, {name(ld)}, Treble {t} Bass {b}")); row(r["dev1_eq"] <= a and r["dev10_eq"] <= b2, f"{c} +12 dB, {name(ld)}, {120 * float(m):.0f} V, Treble {t} Bass {b}: the hotter output device {r['dev1_w']:.0f} W over 1 ms, {r['dev10_w']:.0f} W over 10 ms, at its voltage as much as {r['dev1_eq']:.0f} and {r['dev10_eq']:.0f} W; allowed at {Tc:.0f} C of case (the sheet's Figs. 4 and 11, less 20 %) {a:.0f} and {b2:.0f} W; room {1 - r['dev1_eq'] / a:.0%} and {1 - r['dev10_eq'] / b2:.0%}")
            row(T <= HOLD if ld in FOUR else T <= HOLD - 10 and W <= 100, s)
    if poor: print("  the poorest joint every row of the die and its output devices would still hold at: %.2f C/W (%s)" % min(poor))
    print(f"worst verdict: {'FAIL' if bad else 'PASS'}, {bad} of {n} rows"); sys.exit(bool(bad))
OUTK = os.path.join(S.ROOT, "work", "worst_knobs.json"); TK = ((82.41, 1.0), (100, 1.0), (220, 1.0), (300, 1.0), (400, 1.0), (300, 0.05))   # Hz, V peak at the pickup
def knobs(tr, ba, load, sag, mains):
    import power as PW
    n, L = int(D1 * SR), int(0.8 * SR); t = np.arange(n) / SR; fade = np.minimum(1, np.minimum(np.arange(n), n - 1 - np.arange(n)) / 480); x = np.concatenate([np.zeros(L)] + [a * fade * np.sin(2 * np.pi * f * t) for f, a in TK])
    def meters(txt):   # ammeters in the chip's own supply leads
        a = [l for l in txt.splitlines() if l.startswith("XPA ")]; assert len(a) == 1 and " vps vns " in a[0]; return txt.replace(a[0], a[0].replace(" vps vns ", " vpsa vnsa ") + "\nVAP vps vpsa 0\nVAN vnsa vns 0")
    for sv in (None, "robust", "tight"):   # the first solver set that finishes
      try:
       with slot.spice_slot(2): o = tran.run_segment(x, dict(S.BASE, gain=10, master=10, sag=sag, treble=tr, bass=ba), probes=("po", "spj", "sk", "vps", "vns", "xa0", "xa", "xb0", "xb"), currents=("VISPK", "VAP", "VAN"), build=PW.build, build_kw=dict(mains=mains, load=load, mute=False, trip=None, switch=False), edit=meters, tag="wsk", os_rate=2, solver=sv); break
      except RuntimeError as e: print("   " + str(e)[:200], flush=True)
    else: sys.exit("worst: no solver set finishes")
    c = {k: o[k] for k in ("po", "spj", "sk", "vps", "vns")} | {k: o["i:" + k] for k in ("VISPK", "VAP", "VAN")} | {"VTA": (o["xa0"] - o["xa"]) / D.XFMR["rw"], "VTB": (o["xb0"] - o["xb"]) / D.XFMR["rw"]}; rms = lambda y: float(np.sqrt(np.mean(y ** 2))); follows(dict(rail=float(min(c["vps"][L - 4800:L].min(), -c["vns"][L - 4800:L].max()))), mains); rows = []
    for k, (f, a) in enumerate(TK):
        q = {v: y[L + k * n + int(D0 * SR):L + (k + 1) * n - 960] for v, y in c.items()}
        rows.append(dict(f=f, amp=a, chip_w=float(np.mean(q["vps"] * q["VAP"] - q["vns"] * q["VAN"] - q["po"] * (q["VAP"] - q["VAN"]))), wind_a=max(rms(q["VTA"]), rms(q["VTB"])), prim_a=rms(q["VTA"] - q["VTB"]) / 6, load_w=float(np.mean((q["spj"] - q["sk"]) * q["VISPK"])), i_rms=rms(q["VISPK"])))
    J = json.load(open(OUTK)) if os.path.exists(OUTK) else {}; J[f"{load} {sag:g} {mains:g} {tr:g} {ba:g}"] = dict(rows=rows, stamp=o["_stamp"]); json.dump(J, open(OUTK, "w"), indent=1)
    b = json.load(open(OUT)).get(f"{load} {sag:g} {mains:g}") if os.path.exists(OUT) else None
    for q in Q: r = max(rows, key=lambda r: r[q]); print(f"  whole amp, {'its speaker' if load is None else f'{load} ohm'}, Sag {sag:g}, {120 * mains:.0f} V, Gain 10, Treble {tr:g}, Bass {ba:g}, Master 10: most {q} {r[q]:.2f} ({r['f']:g} Hz, {r['amp']:g} V)" + (f"; the bench's most {max(x[q] for x in b['rows']):.2f}" if b else ""), flush=True)
def follows(o, mains):   # the bench has to have the mains it was asked for: the silent rails against the winding's peak less the bridge's two drops
    want = 20 * 2 ** 0.5 * mains - 1.1; print(f"  silent rails {o['rail']:.2f} V at {120 * mains:.0f} V of mains, {want:.1f} expected", flush=True)
    if abs(o["rail"] / want - 1) > 0.05: sys.exit("worst: STOP, the rails do not follow the mains")
def tones(load, sag, mains, freqs):
    A = 14.8; n = int(D1 * SR); t = np.arange(n) / SR; c = [(f, lv, sq) for f in freqs for sq in (0, 1) for lv in LEVELS]
    ch = sum(np.sin(2 * np.pi * q * t) for q in AMAJ); ch /= np.abs(ch).max(); u = lambda f: ch if f == 'chord' else np.sin(2 * np.pi * f * t); w = np.concatenate([A * lv * (np.clip(4 * u(f), -1, 1) if sq else u(f)) for f, lv, sq in c]); L = S.LEAD
    o = C.play(np.r_[np.zeros(L), w], SR, mains, 0, load, 0, front=S.front(10, sag), windows=[(L / SR - 0.1, L / SR)] + [((L / SR) + k * D1 + D0, (L / SR) + (k + 1) * D1 - 0.002) for k in range(len(c))]); follows(o.pop(0), mains)
    J = json.load(open(OUT)) if os.path.exists(OUT) else {}
    J[f"{load} {sag:g} {mains:g}"] = dict(A=A, src=N.src_hash(), rows=[dict(f=f, level=lv, square=sq, **r) for (f, lv, sq), r in zip(c, o)]); json.dump(J, open(OUT, "w"), indent=1); report(f"{load} {sag:g} {mains:g}")
TB = [(10, 10), (0, 10), (10, 0), (0, 0)]; CLIPS = (("riff", 0.3, 1.0), ("chord", 1.4, 0.7)); FN = lambda t, b: os.path.join(S.ROOT, "work", f"worst_{t:g}_{b:g}.npz")
def rec(tbs):
    import amp_sanity as AS
    x = np.zeros(int(2.2 * SR)); k = 10 ** (12 / 20); s = dict(riff=k * di.emf_from_jack(PP.loud("redrocks", 1.0)) / S.VFS, chord=k * AS.held_chord())
    for n, a, d in CLIPS: y = np.array(s[n][:int(d * SR)], float); y[-480:] *= np.linspace(1, 0, 480); x[int(a * SR):int(a * SR) + len(y)] += y
    for t, b in tbs:
        with slot.spice_slot(2): o = tran.run_segment(x * S.VFS, dict(S.BASE, gain=10, master=10, sag=0, treble=t, bass=b), probes=("mx",), supply="dc", tag="wst", os_rate=2)
        np.savez(FN(t, b), mx=o["mx"], stamp=o["_stamp"]); print(f"kept Treble {t:g} Bass {b:g}: mixer {np.abs(o['mx']).max():.1f} V at most   {o['_stamp']}", flush=True)
def playing(load, sag, mains):
    L = S.LEAD
    for t, b in [q for q in TB if os.path.exists(FN(*q))]:
        o = C.play(np.r_[np.zeros(L), np.load(FN(t, b))["mx"].astype(float)], SR, mains, 0, load, 0, front=S.front(10, sag), windows=[(L / SR - 0.1, L / SR)] + [(L / SR + a + 0.05, L / SR + a + d - 0.01) for _, a, d in CLIPS]); follows(o.pop(0), mains)
        J = json.load(open(OUTP)) if os.path.exists(OUTP) else {}; J[f"{load} {sag:g} {mains:g} {t:g} {b:g}"] = {n: dict(r, src=N.src_hash()) for (n, _, _), r in zip(CLIPS, o)}; json.dump(J, open(OUTP, "w"), indent=1)
        print(f"  {'its speaker' if load is None else f'{load} ohm'}, Sag {sag:g}, {120 * mains:.0f} V, Gain 10, Treble {t:g}, Bass {b:g}, Master 10: " + "; ".join(f"{n} +12 dB: " + ", ".join(f"{q} {r[q]:.2f}" for q in Q) for (n, _, _), r in zip(CLIPS, o)), flush=True)
def report(only=None):
    for k, j in json.load(open(OUT)).items():
        if only and k != only: continue
        ld, sag, m = k.split(); print(f"  {'its speaker' if ld == 'None' else ld + ' ohm'}, Sag {sag}, {120 * float(m):.0f} V: " + "; ".join(f"most {q} {r[q]:.2f} ({hz(r)}, {'square-like' if r['square'] else 'as it is'}, of {r['level'] * j['A']:.1f} V)" for q in Q for r in [max(j["rows"], key=lambda r: r[q])]), flush=True)
if __name__ == "__main__":
    if sys.argv[1] == "report": report()
    elif sys.argv[1] == "verdict": verdict()
    elif sys.argv[1] == "knobs": knobs(float(sys.argv[2]), float(sys.argv[3]), arg("--load", None), arg("--sag", 0), arg("--mains", 1.1))
    elif sys.argv[1] == "rec": v = list(map(float, sys.argv[2:])); rec(list(zip(v[::2], v[1::2])) or TB)
    elif sys.argv[1] == "playing": playing(arg("--load", None), arg("--sag", 0), arg("--mains", 1.1))
    else: tones(arg("--load", None), arg("--sag", 0), arg("--mains", 1.1), arg("--freqs", FREQS))
