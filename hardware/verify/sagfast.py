"""Sag's map and its options, fast (SPDX-License-Identifier: AGPL-3.0-or-later), 2026-12-24. The preamp runs from regulated rails and does not see Sag, and nothing after the Master loads or feeds back
into what is before it (an op-amp drives the pot). So the mixer's output is recorded once per Gain, and played into the rest: the deck's own lines from the Master to the chip (the pot, the driver
pair, the infrasonic stage) and cleanpower.py's bench (chip, output network, speaker, transformer, bridge, reservoirs, Sag). (Until 05:06 the recording was the chip's input, scaled for the other
Masters: wrong below Master 10, because the driver pair is after the Master and limits.) The measures are the family suite's for a supply knob (amp_sanity.py, sag_components), speaker signal, cab off:
  soft     distortion of a 196 Hz sine at 0.03 FS (dB)           squash   a held E5 chord's first 30 ms over its 100-400 ms (dB)
  comp6    compression of a 220 Hz sine at -6 dBFS (dB)          sustain  the decay rate of a 196 Hz note that falls 10 dB/s (dB/s)
and beside them: loud, the loudest half of Red Rocks' frames (dB); swell, the family's no-pumping rule: how far the chord's or the note's own 100 ms level climbs back
above its lowest point from 150 ms on, less the same at Sag 0 (dB, at most 1); after, the largest swing under 30 Hz
at the speaker from 60 ms after the chord's end until the next note (V peak); room, from what the chip is asked for (the same signal
with its limits lifted 20 V, so that its own clipping does not hide it) to its limit at that moment: at the highest peak and at 99 % of the time (dB, negative: clipping), and the share of the time past it.
The rule for each quarter: at least 1 dB of one component (sustain 0.5 dB/s), and none over 60 % of the components' sum. 1.0 FS = 1.6 V of pickup EMF.
    sagfast.py rec [GAINS]                                  -> work/sagfast_gG.npz
    sagfast.py hand [planted] [--gains --sag --mains]       the volts in hand of Sag's amplifiers on the playing file and on held tones at the most current, the droop per strength, eight strums a second; planted: a circuit it must catch
    sagfast.py recplay [GAINS]                              -> work/sagplay_gG.npz, the playing file for `hand`
    sagfast.py check G M SAG                                the chord, one cell, against the whole amp on its transformer supply
    sagfast.py map [--sag '[2.5, 5, 7.5, 10]'] [--gains '[5, 10]'] [--masters '[6, 10]'] [--mains 1.0] [--pot 0.8]      each setting against Sag 0; --pot: the Sag pot's track at that share of its value"""
import json, os, sys, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE)); sys.path[:0] = [os.path.join(ROOT, "tools"), HERE, os.path.dirname(HERE)]
import paths; sys.path.insert(0, paths.suite_dir())
import tran, slot, di, cleanpower as C, design as D, playpower as PP
from spice import run, wr, N
SR = 48000; VFS = 1.6; BASE = dict(shade=0, reverb=0); FN = lambda g: os.path.join(ROOT, "work", f"sagfast_g{g:g}.npz"); GAP = 0.25; LO = -36
SEG = {}; _t = 0.3
for _n, _d in (("chord", 0.6), ("note", 2.1), ("soft", 0.7), ("low", 0.5), ("six", 0.6), ("riff", 1.5)): SEG[_n] = (_t, _d); _t += _d + GAP
LEN = _t
def stim():
    import amp_sanity as A
    x = np.zeros(int(LEN * SR)); tt = lambda d: np.arange(int(d * SR)) / SR; sn = lambda f, L, d: 10 ** (L / 20) * np.sin(2 * np.pi * f * tt(d))
    s = dict(chord=A.held_chord()[:int(0.6 * SR)], note=sn(196, -12, 2.1) * 10 ** (-10 * tt(2.1) / 20), soft=0.03 * np.sin(2 * np.pi * 196 * tt(0.7)), low=sn(220, LO, 0.5), six=sn(220, -6, 0.6), riff=di.emf_from_jack(PP.loud("redrocks", 1.5)) / VFS)
    for n, y in s.items(): y = np.array(y[:int(SEG[n][1] * SR)], float); y[-960:] *= np.linspace(1, 0, 960); i = int(SEG[n][0] * SR); x[i:i + len(y)] += y
    return x * VFS
PLAY = {}; _t = 0.3   # the playing file: a chord at three strengths and a note, eight strums a second, and the chord and the riff 12 dB over
for _n, _d in (("chord", 0.5), ("chord -12 dB", 0.5), ("chord -24 dB", 0.5), ("note -12 dB", 0.5), ("strum", 1.5), ("chord +12 dB", 0.5), ("riff +12 dB", 1.0)): PLAY[_n] = (_t, _d); _t += _d + GAP
FNP = lambda g: os.path.join(ROOT, "work", f"sagplay_g{g:g}.npz")
def stim_play():
    import amp_sanity as A
    a, d = PLAY["riff +12 dB"]; x = np.zeros(int((a + d + GAP) * SR)); c = A.held_chord(); k = lambda L: 10 ** (L / 20); tt = np.arange(SR) / SR; one = c[:SR // 8].copy(); one[-96:] *= np.linspace(1, 0, 96)
    s = {"chord": c, "chord -12 dB": k(-12) * c, "chord -24 dB": k(-24) * c, "note -12 dB": k(-12) * np.sin(2 * np.pi * 196 * tt) * 10 ** (-10 * tt / 20), "strum": np.concatenate([one * k(-3 * (j % 2)) for j in range(12)]),
         "chord +12 dB": k(12) * c, "riff +12 dB": k(12) * di.emf_from_jack(PP.loud("redrocks", 1.0)) / VFS}
    for n, y in s.items(): y = np.array(y[:int(PLAY[n][1] * SR)], float); y[-480:] *= np.linspace(1, 0, 480); i = int(PLAY[n][0] * SR); x[i:i + len(y)] += y
    return x * VFS
def rec(gs, play=False):
    for g in gs:
        FN = FNP if play else globals()["FN"]
        with slot.spice_slot(2): o = tran.run_segment(stim_play() if play else stim(), dict(BASE, gain=g, master=10, sag=0), probes=("mx",), supply="dc", tag="sgr", os_rate=2)
        np.savez(FN(g), mx=o["mx"], stamp=o["_stamp"]); print(f"kept gain {g:g}: {o['_secs']:.0f} s   {o['_stamp']}", flush=True)
def front(m, sag=0, planted=False):
    """(node, lines): the deck from the mixer's output to the chip's input at Master m, on ideal +-15 V and +22 V, with Sag's own circuit from the sense resistor to the driver pair's sources.
    planted: a circuit that must fail `hand`: one amplifier after the rectifier instead of two, its knob a plain divider at its output, so that it has to give the whole droop at every setting
    (2026-12-24: it sat at its rail for 83 % of a loud riff at Sag 5, and the squash figure did not show it)"""
    t = N.build(dict(BASE, gain=5, master=m, sag=sag), supply="dc").splitlines(); i = [k for k, l in enumerate(t) if l.startswith("CMTOP mx ")]; j = [k for k, l in enumerate(t) if l.startswith("XPA ")]; assert len(i) == len(j) == 1
    q = [l for l in t if l[1:3] == "DP" and l.split()[0][3:] and l[0] in "RCDX"]; assert len(q) == 26, len(q)
    if planted: x = sag / 10; q = [l for l in q if l.split()[0] in ("RDP1", "RDP2", "CDP1", "XDPA")] + [f"DDP1 dph dpo BAV199\nDDP2 dpo dpa BAV199\nRDP3 sk dpb 1.4k\nRDP4 dph dpb 698\nRDP5 dpw dpb 120k\nCDP2 dpw dpb 0.68u\nXDPC 0 dpb dpw vp15 vn15 OPA4140\nRDPA dpw dpe {max((1 - x) * 20e3, 1):g}\nRDPB dpe 0 {max(x * 20e3, 1):g}\nRDPK dpe s4 37.4k"]
    return "mx", "\n".join([f"VP15 vp15 0 {D.VOP}", f"VN15 vn15 0 {-D.VOP}", f"VJF vj 0 {D.VJ}"] + t[i[0]:j[0]] + q + (["CW1 dph 0 10p\nCW2 dpa 0 5p\nCW3 dpb 0 5p"] if planted else []))
db = lambda p: 10 * np.log10(p + 1e-20)
def lines(y, f, n=10):
    t = np.arange(len(y)) / SR; K = np.arange(1, n + 1); A = np.c_[np.cos(2 * np.pi * f * np.outer(t, K)), np.sin(2 * np.pi * f * np.outer(t, K)), np.ones(len(y))]; q = np.linalg.lstsq(A, y, rcond=None)[0]; return np.hypot(q[:n], q[n:2 * n])
def squash(y, i): e = lambda a, b: db(np.mean(y[i + int(a * SR):i + int(b * SR)] ** 2)); return float(e(0, 0.03) - e(0.1, 0.4))
CARD = open(N.MODELS).read()
LEAD = int(0.8 * SR)
def play(w, mains, sag, load=None, **k):
    """cleanpower.play after 0.8 s of silence: the bench starts with empty reservoirs, and 30 ohm into 4.7 mF needs that long"""
    return tuple(x[LEAD:] for x in C.play(np.r_[np.zeros(LEAD), w], SR, mains, sag, load, 0, wave=True, **k))
def asked(w, fr, mains):
    """what the chip is asked for: the same signal with its limits lifted 20 V, so that it never clips"""
    return play(w, mains, 0, front=fr, lift=20)[2]
def measure(y, rail, yi, top, bot, ask):
    cut = lambda n, a=0.0, b=None: y[int((SEG[n][0] + a) * SR):int((SEG[n][0] + (b or SEG[n][1] - 0.03)) * SR)]; o = {}
    h = lines(cut("soft", 0.2), 196); o["soft"] = float(20 * np.log10(np.sqrt((h[1:] ** 2).sum()) / h[0])); o["squash"] = squash(y, int(SEG["chord"][0] * SR))
    o["comp6"] = float(20 * np.log10(lines(cut("six", 0.2), 220)[0] / lines(cut("low", 0.2), 220)[0]) - (-6 - LO)); z = cut("note"); e = np.array([db(np.mean(z[k:k + 480] ** 2)) for k in range(0, len(z) - 480, 480)]); t = np.arange(len(e)) * 0.01; m = (t > 0.3) & (t < 2.0)
    o["sustain"] = float(np.polyfit(t[m], e[m], 1)[0]); f = np.sort([db(np.mean(cut("riff")[k:k + 960] ** 2)) for k in range(0, int(1.45 * SR), 960)]); o["loud"] = float(f[len(f) // 2:].mean())
    mom = lambda q: np.array([db(np.mean(q[k:k + 4800] ** 2)) for k in range(0, len(q) - 4800, 480)]); o["_mom"] = {n: mom(cut(n)) for n in ("chord", "note", "riff")}
    k = min(len(ask), len(top)); use = np.where(ask[:k] > 0, ask[:k] / top[:k], ask[:k] / bot[:k]); o["room"] = []
    for n in ("riff", "chord"): u = use[int(SEG[n][0] * SR):int((SEG[n][0] + SEG[n][1]) * SR)]; o["room"].append(f"{-20 * np.log10(u.max()):+.1f}/{-20 * np.log10(np.percentile(u, 99)):+.1f} dB, {100 * np.mean(u > 1):.0f} %")
    from scipy.signal import butter, sosfiltfilt
    k = int((SEG["chord"][0] + SEG["chord"][1]) * SR); lo = sosfiltfilt(butter(2, 30, fs=SR, output="sos"), y); o["after"] = float(np.abs(lo[k + 2880:k + int(GAP * SR) - 480]).max())
    a = int(SEG["riff"][0] * SR); o["droop"] = float(rail[a - 2400:a].mean() - rail[a:a + int(1.5 * SR)].min()); return o
def against(q, z):
    d = {k: q[k] - z[k] for k in ("soft", "squash", "comp6", "sustain", "loud")}; up = lambda e: float(np.max(e[15:] - np.minimum.accumulate(e[15:]))); w = max(up(q["_mom"][n]) - up(z["_mom"][n]) for n in ("chord", "note"))
    return d, w
if __name__ == "__main__":
    arg = lambda n, d: json.loads(sys.argv[sys.argv.index(n) + 1]) if n in sys.argv else d
    if sys.argv[1] in ("rec", "recplay"): rec([float(x) for x in sys.argv[2:]] or [5, 10], sys.argv[1] == "recplay")
    elif sys.argv[1] == "check":
        g, m, s = map(float, sys.argv[2:5]); n = int((SEG["chord"][0] + SEG["chord"][1]) * SR); w = np.load(FN(g))["mx"].astype(float)[:n]; i = int(SEG["chord"][0] * SR); r = []
        for x in (0, s):
            y = play(w, 1.0, 0, front=front(m, x))[0]
            with slot.spice_slot(2): o = tran.run_segment(stim()[:n], dict(BASE, gain=g, master=m, sag=x), probes=("spj", "sk"), supply="xfmr", tag="sgc", os_rate=2)
            f = o["spj"] - o["sk"]; k = min(len(y), len(f)); lv = lambda q: db(np.mean(q[i:k] ** 2)); r.append((squash(y, i), squash(f, i), lv(y), lv(f), np.sqrt(np.mean((y[i:k] - f[i:k]) ** 2) / np.mean(f[i:k] ** 2))))
        print(f"G{g:g} M{m:g} Sag {s:g} against 0, chord: squash fast {r[1][0] - r[0][0]:+.2f}, whole amp {r[1][1] - r[0][1]:+.2f} dB; level fast {r[1][2] - r[0][2]:+.2f}, whole amp {r[1][3] - r[0][3]:+.2f} dB; waveforms differ by {20 * np.log10(r[0][4]):.0f} / {20 * np.log10(r[1][4]):.0f} dB at Sag 0 / {s:g}   {o['_stamp']}")
    elif sys.argv[1] == "hand":
        # playing, 12 dB over it included: does any of Sag's amplifiers reach its limit, does the droop follow the playing, does a fast strum pump. LIM: an OPA4140's guaranteed swing (0.35 V short of a rail into 2k)
        # on the lowest rail an LM317 or LM337 may give (1.20 V of reference: 14.3 V)
        PL, LIM, bad = "planted" in sys.argv, 13.9, 0; amp = ("dpo", "dpw") if PL else ("dpo", "dps", "dpw")
        for mains in arg("--mains", [1.0]):
            for g in arg("--gains", [10, 5]):
                w = np.load(FNP(g))["mx"].astype(float); base = None; dbs = lambda y: np.array([db(np.mean(y[int((PLAY["strum"][0] + 0.125 * j) * SR):int((PLAY["strum"][0] + 0.125 * j + 0.12) * SR)] ** 2)) for j in range(12)])
                for kn in sorted({0.0, *arg("--sag", [2.5, 5, 7.5, 10])}):
                    y, _, _, _, _, sk, *a = play(w, mains, 0, front=front(arg("--master", 10), kn, PL), extra=("sk",) + amp); pk = [float(np.abs(x).max()) for x in a]; at = [max(PLAY, key=lambda n: float(np.abs(x[int(PLAY[n][0] * SR):int((PLAY[n][0] + PLAY[n][1]) * SR)]).max())) for x in a]
                    ko = max(pk) >= LIM; bad += ko; mean = lambda n, x: float(np.mean(np.abs(x)[int((PLAY[n][0] + 0.1) * SR):int((PLAY[n][0] + 0.4) * SR)])); rows = [(n, mean(n, sk) / D.PA["Rsense"], mean(n, a[-1])) for n in ("chord +12 dB", "chord", "chord -12 dB", "chord -24 dB", "note -12 dB")]
                    print(f"  {120 * mains:3.0f} V G{g:g} knob {kn:<4g}: volts in hand " + ", ".join(f"{n} {LIM - p:+.1f} ({q})" for n, p, q in zip(amp, pk, at)) + ("  FAIL" if ko else "") + ("" if not kn else "; speaker's mean current, droop at the last amplifier, V per A: " + ", ".join(f"{n} {c:.2f} A {v:.2f} V {v / c:.2f}" for n, c, v in rows)), flush=True)
                    e = dbs(y)
                    if base is None: base = e
                    else: d = e - base; q = d[2:]; print(f"            strum by strum against 0, dB: " + " ".join(f"{v:+.1f}" for v in d) + f"; from the third on it climbs back at most {float(np.max(q - np.minimum.accumulate(q))):.2f}", flush=True)
        TONES = (82.41, 110, 165, 220, 300, 400, 550); A = 14.8; n = int(0.45 * SR); t = np.arange(n) / SR   # the most current, whatever the preamp's knobs: each tone held, square-like, up to the mixer op-amp's own limit
        w = np.concatenate([A * np.clip(4 * np.sin(2 * np.pi * f * t), -1, 1) * np.minimum(1, (n - np.arange(n)) / 480) for f in TONES])
        for load, kn in [(None, k) for k in sorted({0.0, *arg("--sag", [2.5, 5, 7.5, 10])})] + ([] if PL else [(4, 2.5), (4, 10)]):
            y, _, _, _, _, sk, *a = play(w, 1.1, 0, load=load, front=front(10, kn, PL), extra=("sk",) + amp); ko = max(float(np.abs(x).max()) for x in a) >= LIM; bad += ko and load is None; I = [float(np.mean(np.abs(sk)[int((j * 0.45 + 0.3) * SR):int((j * 0.45 + 0.43) * SR)])) / D.PA["Rsense"] for j in range(len(TONES))]
            print(f"  132 V, {A:.1f} V square-like at the mixer, {'its speaker' if load is None else '4 ohm, by mistake'}, knob {kn:<4g}: speaker's mean current " + ", ".join(f"{f:g} Hz {i:.2f}" for f, i in zip(TONES, I)) + " A; volts in hand " + ", ".join(f"{q} {LIM - float(np.abs(x).max()):+.1f} ({TONES[min(int(np.abs(x).argmax() / n), len(TONES) - 1)]:g} Hz)" for q, x in zip(amp, a)) + ("  FAIL" if ko and load is None else ""), flush=True)
        print("sagfast hand:", "FAIL" if bad else "PASS", f"{bad} rows with an amplifier at its limit"); sys.exit(bool(bad))
    else:
        mains, oh, D.SAG = arg("--mains", 1.0), arg("--sag", [2.5, 5, 7.5, 10]), dict(D.SAG, Pot=D.SAG["Pot"] * arg("--pot", 1.0)); print(f"mains x {mains:g}, Sag pot {D.SAG['Pot']:g} ohm")
        for m in arg("--masters", [10, 6]):
            for g in arg("--gains", [10, 5]):
                w = np.load(FN(g))["mx"].astype(float); ask = asked(w, front(m), mains); Q = [measure(*play(w, mains, 0, front=front(m, r)), ask) for r in [0] + oh]; z = Q[0]; cmp = ("soft", "squash", "comp6", "sustain")
                print(f"  G{g:<2g} M{m:<2g}  Sag 0: room riff {z['room'][0]}, chord {z['room'][1]}; soft {z['soft']:.1f} dB, squash {z['squash']:+.2f}, comp6 {z['comp6']:+.2f}, sustain {z['sustain']:+.2f} dB/s, after {z['after']:.3f} V, loud {z['loud']:+.2f} dB")
                for r, q in zip(oh, Q[1:]): d, sw = against(q, z); print(f"        Sag {r:4g}: " + "  ".join(f"{c} {d[c]:+5.2f}" for c in cmp) + f"  loud {d['loud']:+5.2f}  swell {sw:4.2f}  after {q['after']:.3f} V  droop {q['droop']:4.1f} V  room {q['room'][0]} | {q['room'][1]}")
                p = [[abs(b[c] - a[c]) for c in cmp] for a, b in zip(Q, Q[1:])]; S = np.sum(p, 1); ok = [max(x[0], x[1], x[2]) >= 1 or x[3] >= 0.5 for x in p]
                print("          steps' sums " + " ".join(f"{x:.2f}" for x in S) + f"; largest share {S.max() / S.sum():.0%}; steps with an effect {sum(ok)} of {len(ok)}", flush=True)
