"""Turning Clip's switch (SPDX-License-Identifier: AGPL-3.0-or-later), 2026-12-25; DESIGN.md, "Turning Clip". The family's rule for a stepped knob, on the decks' own lines, from the follower ahead of the pad (driven at the Gain pot's wiper) to the one behind the ceilings, each deck's contacts
bridged for 20 ms between two positions (make before break; the time is assumed), all together or one deck 5 or 10 ms late, up and down.
  chord [PAIR ...] [--moments 4]   under a held chord, quiet, soft and loud (0.1, 1 and 3 V at the pad, Master 5) and hard (Gain and Master 10: 10 V, cut off as Q2 cuts it, with and without the driver's and the power amplifier's limits):
      all bridged (a knob left between two positions): the level within 1 dB of the two positions', the peak at most 1 dB over the higher one's;
      all decks together, or one of them 5 or 10 ms late: each contact's move is held, at the speaker, to a plain 3.0 dB change of level at the same moment of the same sound, down from the louder of the sounds before and after it: no larger
      a jump, and nothing left over beyond a clean switch that is larger than that change's own worst 1 ms (below). The figure before 2026-12-25 17:20, against a 3.0 dB step of the deck that moves (the one with the largest step, if several do),
      is printed beside it, not judged. Each pair is kept in work/clipturn/ until the circuit changes.
  control [PAIR ...] whether that reading can be wrong
  quiet [PAIR ...]   nothing playing, 70 C: every op-amp input 3 mV and its sheet's input current off, every leakage at its bound (the strings' all one way, or all), one deck late or none: the loudest moment at the speaker, 20 Hz to
      20 kHz, Gain, Treble, Bass, Master and Reverb 10, under the larger of 8.67 mV and the amp's own hiss (the level it exceeds 0.1 % of the time) at the quieter of the two positions with Gain at 0, where it is lowest
  guard              the switch swept 0 to 11 and back in half a second each way under the loud chord, together and with B, C or D late: the output held to the rails, into the speaker protection's own bench: the switch must stay closed
  whole PAIR [--deck A..E|all] [--ends]   the hard chord through the whole amp, at eight moments each way: it decides what the hard chord leaves over where the driver's still curve and 26 V read over 0.8
  ends               the same with the ladders' 1 % resistors at their worse ends: quiet by calculation, all ten pairs; in the circuit at every loudness, 2-3 and 3-4
  settle [POS ...] [--oldgate]   half a second of a 110 Hz tone, 1, 5, 7, 10 and 13.5 V at the follower's input, and one of -13.5 / +7.6 V (hard playing at Gain 10 gives -13.3 / +7.3), that stops; 20, 50, 100, 200 ms and 1 s later a soft note
      (0.02 V at the pad). Burst and note less the burst alone, against the note alone: the level within 0.5 dB in every 20 ms, no third octave within 30 dB of the loudest off by more than 1 dB. The burst alone: from 50 ms
      after it at least 20 dB under the note. --oldgate: the pair's gate behind 1 uF and 1M again, 7 and 10 V only: it has to fail
  ... --bothlate     whole, screen, quiet: both contacts of B, or of C, off the others' time together, not one of the two; also what a pair with a dead contact does
  report             the kept pairs"""
import threading, argparse, copy, hashlib, json, os, re, sys, tempfile
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from spice import run, wr, N, D
import leak, ac
from scipy.interpolate import CubicSpline; from scipy.signal import resample_poly, butter, sosfiltfilt

SR = 48000; P = 1 / 55; YARD = "3.0 dB of level; 0.1, 1, 3, 10 V"; TB = 0.020; LAGS = (0.005, 0.010); THREADS = int(os.environ.get("CT_THREADS", 2)); GAP = 8 * P; OUT = os.path.join(os.path.dirname(os.path.dirname(HERE)), "work", "clipturn"); OPMAX = 12.5
EL = dict(A="RPDX", B="RS1X", C="RS1AF", D="RS1DT", E="CS1F"); PROBE = ("cw", "S1ai", "S1o", "S1c", "S1mo")
db = lambda x: 20 * np.log10(x)
OLDGATE = False   # settle's control: the pair's gate behind 1 uF and 1M, as it was; it has to fail
_c = D.CLIPS
GAIN = dict(A=lambda r: -db(1 + r / _c["R0"]), B=lambda r: db(1 + r / _c["R0s"]), C=lambda r: db(1 + r / _c["Rg"]), D=lambda r: -db(1 + r / (_c["Rd"] + _c["Rc"])))
OHMS = dict(A=lambda g: _c["R0"] * (10 ** (-g / 20) - 1), B=lambda g: _c["R0s"] * (10 ** (g / 20) - 1), C=lambda g: _c["Rg"] * (10 ** (g / 20) - 1), D=lambda g: (_c["Rd"] + _c["Rc"]) * (10 ** (-g / 20) - 1))
R = {d: [max(k[d], N.RMIN) for k in D.clip_decks()] for d in "ABCD"}; CF = [k["E"] for k in D.clip_decks()]
def stage(pos=5):
    """the deck's lines from the follower ahead of the pad (driven at gaw, the Gain pot's wiper) to the follower behind the ceilings (a position with every deck's element in it)"""
    t = N.build(dict(gain=10, clip=pos, sag=0), supply="dc").splitlines(); i = [k for k, l in enumerate(t) if l.startswith("XBG ")]; j = [k for k, l in enumerate(t) if l.startswith("RBP1 ")]; assert len(i) == len(j) == 1
    el = [l for l in t[i[0]:j[0]] if l.strip()]
    if OLDGATE: k = [n for n, l in enumerate(el) if l.startswith("RGJ ")]; assert len(k) == 1; el[k[0]:k[0] + 1] = ["CCJ cpp gja 1e-06", "RLJ gja 0 1e+06"]
    assert all(sum(l.split()[0] == e for l in el) == (1 if d != "E" or any(CF) else 0) for d, e in EL.items()); return el   # (no deck E since 2026-12-27: its place in the tools stays empty)
def pwl(q, f, tr): return "PWL(" + " ".join(f"{t:.9g} {y:.8g}" for k, (t, r) in enumerate(q) for t, y in ([(0.0, f(r))] if k == 0 else [(t, f(q[k - 1][1])), (t + tr, f(r))])) + ")"
TR = float(os.environ.get("CT_TR", 2e-6))   # s in which a contact closes or opens (a straight ramp of its conductance)
def moving(el, ev, tr=None, bleed=False):
    """the lines with decks A to D as resistances that follow ev[deck] = [(time, ohms), ...] and deck E's capacitors ev["E"] = [(time, {farads in contact}), ...]"""
    o = []; tr = tr or TR
    for l in el:
        w = l.split(); d = next((d for d, e in EL.items() if e == w[0]), None)
        if d is None: o.append(l)
        elif d != "E": o += [f"VZG{d} zg{d} 0 {pwl(ev[d], lambda r: 1 / r, tr)}", f"B{w[0]} {w[1]} {w[2]} I = v({w[1]},{w[2]})*v(zg{d})", f"RZG{d} {w[1]} {w[2]} 1g"]   # (1 G: a path for DC before the solver has the first conductance)
        else:
            for k, c in enumerate(sorted({c for _, s in ev["E"] for c in s if c})):
                o += [f"VZGE{k} zgE{k} 0 {pwl(ev['E'], lambda s: 1.0 if c in s else 1e-9, tr)}", f"C{w[0]}{k} {w[1]} zmE{k} {c:g}", f"BZE{k} zmE{k} {w[2]} I = v(zmE{k},{w[2]})*v(zgE{k})"] + [f"RZE{k} zmE{k} {w[1]} {'10meg' if bleed else '1g'}"]   # (bleed: a capacitor out of contact has gone to 0 V)
    return o
SETS = (os.environ.get("CT_SET", "reltol=1e-3 abstol=1e-10 vntol=1e-5"), "reltol=5e-4 abstol=1e-10 vntol=1e-5 itl4=200", "reltol=2e-3 abstol=1e-9 vntol=2e-5 itl4=200", "reltol=7e-4 abstol=2e-10 vntol=1e-5 itl4=500 gmin=1e-11"); QUIET = ("reltol=1e-4 abstol=1e-12 vntol=1e-8", "reltol=3e-4 abstol=3e-12 vntol=2e-8 itl4=200", "reltol=2e-4 abstol=1e-11 vntol=2e-8 itl4=500 gmin=1e-13")
def solve(lines, T, step, probes, sets, temp=None):
    """the probes on an even grid; the next solver set if a run stops short (ngrun refuses it)"""
    T = np.ceil(T * 1e3) / 1e3
    for s, st in [(s, step) for s in sets] + [(sets[0], step / 2), (sets[1], step / 4)]:   # the solver's next set if it stops short, then finer steps
        try: d, _ = run(f"* Clip turned\n.include {N.MODELS}\nVP15 vp15 0 {D.VOP}\nVN15 vn15 0 {-D.VOP}\nVJF vj 0 {D.VJ}\n" + "\n".join(lines) + f"\nRLDT cw 0 10k\n" + (f".temp {temp:g}\n" if temp else "") + f".options method=gear {s}\n.save " + " ".join(f"v({p})" for p in probes)
                        + f"\n.tran {st:.9g} {T:.6g} 0 {st:.9g}\n.control\nrun\nwrdata @D@/o.txt " + " ".join(f"v({p})" for p in probes) + "\n.endc\n.end\n", "cturn")
        except Exception as e: err = e; continue
        t, v = wr(os.path.join(d, "o.txt"), len(probes)); __import__("shutil").rmtree(d); assert t[-1] >= T - 1e-6, t[-1]; g = np.arange(int(T / step)) * step; return g, np.array([np.interp(g, t, x) for x in v]).T
    raise err
WAVE = os.environ.get("CT_WAVE") or os.path.join(HERE, "clip_chord.txt")   # (2026-12-26) what the whole amp gives the pad on the hard chord, one period in volts (`clip_turn.py wave` writes it, whole() checks it). It was the sum of four sines cut off at -13.3 and +7.3 V: a different wave (likeness 0.865, 4.76 V rms for 3.42), and on it the quick
#   circuit missed what the whole amp left over at Clip 8-9 (0.86 for 2.39; on this wave 2.55)
AMPS = ((0.1, "quiet"), (1.0, "soft"), (3.0, "loud"), (10.0, "hard"))   # V at the pad's follower. Quiet: under every string and ceiling, so nothing takes anything off a step. Hard: Gain and Master 10, the chord as the whole amp gives it there (WAVE), -10.2 to +6.5 V
def chord(a):
    w = f"{a / 2:g}*(sin(2*pi*110*time)+.7*sin(2*pi*165*time+1)+.5*sin(2*pi*220*time+2)+.35*sin(2*pi*275*time+.5))"
    if a < 10: return f"BTIN gaw 0 V = {w}*min(time/.02,1)"
    y = np.loadtxt(WAVE); return "VHCH hch 0 PWL(" + " ".join(f"{k * P / len(y):.9g} {v:.6g}" for k, v in enumerate([*y, y[0]])) + ") r=0\nBTIN gaw 0 V = v(hch)*min(time/.02,1)"
def hard(T):
    """the hardest recording's chord at the jack (0.96 V peak)"""
    n = np.arange(int(T * SR)) / SR; w = np.sin(2 * np.pi * 110 * n) + .7 * np.sin(2 * np.pi * 165 * n + 1) + .5 * np.sin(2 * np.pi * 220 * n + 2) + .35 * np.sin(2 * np.pi * 275 * n + .5); return w * .958 / np.abs(w).max() * np.minimum(n / .02, 1)
def stimulus(u, k0=0, y=None):
    """how far what the amp gives the pad (volts from sample k0 of a run on) is from the wave the quick circuit gets, of that wave's rms; over 3 % it stops: the two would no longer judge the same sound"""
    y = np.loadtxt(WAVE) if y is None else y; w = np.interp(((k0 + np.arange(len(u))) / SR / P) % 1 * len(y), np.arange(len(y) + 1), np.r_[y, y[0]]); x = float(np.std(u - u.mean() - w) / np.std(y))
    if x > 0.03: raise ValueError(f"the quick circuit's hard chord isn't what this amp gives the pad ({100 * x:.1f} % off): run clip_turn.py wave")
    return x
def planted():
    """the wave the quick circuit had until 2026-12-26, four sines cut off at -13.3 and +7.3 V: it has to be refused, and the amp's own accepted"""
    t = np.arange(873) * P / 873; y = np.clip(5 * (np.sin(2 * np.pi * 110 * t) + .7 * np.sin(2 * np.pi * 165 * t + 1) + .5 * np.sin(2 * np.pi * 220 * t + 2) + .35 * np.sin(2 * np.pi * 275 * t + .5)), -13.3, 7.3); y -= y.mean()
    n = np.arange(9600); g = np.loadtxt(WAVE); u = np.interp((n / SR / P) % 1 * 873, np.arange(874), np.r_[g, g[0]]); ok = stimulus(u) < 1e-6
    try: stimulus(u, y=y); ok = False
    except ValueError as e: print(f"planted, the wave used before: refused ({e})")
    print(f"clip_turn planted: {'PASS' if ok else 'FAIL'}"); return not ok
def wave():
    sys.path.insert(0, os.path.join(HERE, "../../tools")); import tran
    o = tran.run_segment(hard(30 * P), dict(gain=10, master=10, treble=10, bass=10, shade=5, clip=11, sag=0, reverb=0), sr=SR, os_rate=4, probes=("gaw", "spj", "sk"), supply="xfmr", source="jack", tag="wave"); y = np.asarray(o["gaw"]); m = 873; g = lambda k: np.interp(k * P + np.arange(m) * P / m, np.arange(len(y)) / SR, y)
    a, b = g(27), g(28); assert np.std(b - a) < 0.005, "not settled"; b = b - b.mean(); np.savetxt(WAVE, b, fmt="%.4f"); print(f"clip_turn wave: {b.min():.2f} to {b.max():.2f} V, {b.std():.2f} V rms -> {os.path.basename(WAVE)}   netlist {N.src_hash()}"); return 0
def seen(q, Y):
    """what the speaker may get: the stages behind Clip as they are, and, hard, with the driver's own limit and the power amplifier's 26 V (Pair.S2, Y2)"""
    if q.amp < 10: return [(q, Y)]
    v = copy.copy(q); v.S = q.S2; return [(q, Y), (v, {k: q.Y2[k] for k in Y})]
DOUBLE = ("B", "C")   # (2026-12-27; --bothlate empties it: both contacts of B or C late or early together, which is also what is left with one of them dead) these run on two contacts in parallel; one of the two stands for a deck that is off the others' time: the pair makes with the earlier one and breaks with the later
def times(d, lag):
    """when a deck lag behind the others (below 0: ahead of them) makes and breaks, from the others' make on"""
    return (min(lag, 0.0), TB + max(lag, 0.0)) if d in DOUBLE else (lag, TB + lag)
def turn(ev, p, q, x, late, lag):
    """one move p -> q at x into ev: every deck bridged (its ladder's nearer tap wins) for TB, then on q; one deck later"""
    for d in "ABCD": m, b = times(d, lag if d == late else 0.0); ev[d] += [(x + m, min(R[d][p], R[d][q])), (x + b, R[d][q])]
    s = x + (lag if late == "E" else 0); ev["E"] += [(s, (CF[p], CF[q])), (s + TB, (CF[q],))]
rest = lambda p: dict({d: [(0.0, R[d][p])] for d in "ABCD"}, E=[(0.0, (CF[p],))])
def through(y, h, sr=SR):
    n = 2 * len(y); F = np.fft.rfftfreq(n, 1 / sr); f, G = h; q = np.log(np.maximum(F, 1e-3)); H = np.interp(q, np.log(f), np.abs(G)) * np.exp(1j * np.interp(q, np.log(f), np.unwrap(np.angle(G)))); H[F < f[0]] *= (F[F < f[0]] / f[0]) ** 2; return np.fft.irfft(np.fft.rfft(y - y[0], n) * H, n)[:len(y)]
def tail(**kn):
    """Clip's output -> the speaker, small signal. (ac.ac gave ngspice's phase, in radians, and it was read here as degrees until 2026-12-26, so this filter and driven() were nearly zero-phase and answered before they were asked; causal() plants an edge to catch that)"""
    f, r = ac.response(dict(dict(gain=10, master=10, treble=10, bass=10, shade=5, clip=6, sag=0, reverb=0), **kn), ["cw", "po"], source="jack", f0=0.02, f1=200e3, ppd=48); return f, r["po"] / r["cw"]
DRIVE = {}
def drive_curve():
    """the driver pair (JQ4A, JQ4B) in the whole netlist, still: its drain against its input, about their rest, the coupling capacitor behind it a battery into RIN4. It gives 1 V or so each way and no more, so at Master 10 it limits before the
    power amplifier does (DESIGN.md, "Turning Clip")"""
    if not DRIVE:
        L = N.build(dict(gain=10, master=10, treble=10, bass=10, shade=5, clip=6, sag=0, reverb=0), supply="dc").splitlines(); i = [k for k, l in enumerate(L) if l.startswith("CC4 ")]; assert len(i) == 1; L[i[0]] = "VG4X g4a 0 DC 0"; t = "\n".join(L) + "\n"
        v0 = float(re.search(r"v\(d4b\) = (\S+)", run(t + ".control\nop\nprint v(d4b)\n.endc\n.end\n", "cturn_d0")[1]).group(1))
        d, _ = run(t + f"VDRX drx 0 DC {v0:.9g}\nRDRX d4b drx {D.DRV['Rin']:g}\n.control\ndc VG4X -4 4 0.05\nwrdata @D@/o.txt v(d4b)\n.endc\n.end\n", "cturn_d1"); a = np.loadtxt(os.path.join(d, "o.txt")); __import__("shutil").rmtree(d); x, y = a[:, 0], a[:, 1] - v0
        DRIVE.update(x=x, y=y / np.interp(0, x, np.gradient(y, x)))
    return lambda u: np.interp(u, DRIVE["x"], DRIVE["y"])
def driven(y, sr=SR):
    """Clip's output -> the speaker at Master 10 (Treble, Bass 10), through the driver's limit and the power amplifier's 26 V"""
    if "H" not in DRIVE:
        c = drive_curve(); f, r = ac.response(dict(gain=10, master=10, treble=10, bass=10, shade=5, clip=6, sag=0, reverb=0), ["cw", "g4a", "po"], source="jack", f0=0.02, f1=200e3, ppd=48); g = lambda a, b: r[a] / r[b]; DRIVE.update(H=((f, g("g4a", "cw")), (f, g("po", "g4a"))), c=c)
    return np.clip(through(DRIVE["c"](through(y, DRIVE["H"][0], sr)), DRIVE["H"][1], sr), -26, 26)
def causal():
    """an edge of 40 us, as a clipped chord has them, into both filters behind Clip: nothing may come out before it goes in. 0.1 % of the largest answer is allowed more than 0.1 ms ahead"""
    bad = 0; sr = 4 * SR; n = 2 * sr; e = int(4e-5 * sr); y = np.zeros(n); y[n // 2:] = 0.01; y[n // 2:n // 2 + e] = 0.005 * (1 - np.cos(np.pi * np.arange(e) / e)); k = n // 2 - int(1e-4 * sr)
    for nm, f in (("tail", lambda y: through(y, tail(), sr)), ("driven", lambda y: driven(y, sr))): z = f(y); z = z - z[0]; x = float(np.abs(z[:k]).max() / np.abs(z).max()); bad += x > 1e-3; print(f"{'FAIL' if x > 1e-3 else 'ok  '} planted, an edge into {nm}: {100 * x:.3f} % of its answer comes more than 0.1 ms before it (0.1 allowed)", flush=True)
    return bad
def onward(f, y, sr):
    """f(y, sr) for a run that stops while the chord sounds, as if it went on with its last period. Cut off, the run's end is a step, and the response through() interpolates isn't causal to the last bit: it leaned back from that step over the last 50 ms and put up to 1.5 V of low frequencies there (found 2026-12-26, and most of it was the phase read in the wrong unit, see tail(): the last turn of
    every run and the last settled state read up to 0.9 of the limit too much). A run whose last period still holds a contact goes on for a few more: turns() gives the last turn 8 periods)"""
    n = int(round(8 * P * sr)); k = P * sr; return f(np.concatenate([y, np.interp(len(y) - 1 - k + (np.arange(1, n + 1) % k), np.arange(len(y)), y)]), sr)[:len(y)]
def hiss(**kn):
    """the level the amp's own hiss exceeds 0.1 % of the time, in the click's band"""
    import noise as NZ
    f, d, _, _ = NZ.noise(dict(dict(gain=0, master=10, treble=10, bass=10, clip=6, sag=0, reverb=0), **kn)); return 3.29 * float(np.sqrt(np.trapezoid((d / np.sqrt((1 + (20 / f) ** 2) * (1 + (f / 2e4) ** 2))) ** 2, f)))
# (2026-12-25) the late deck's reading, the family's: a masked-click reading put a 3.0 dB step under a 2.5 dB one, so it could not hold decks to a 3.0 dB yardstick. Two readings instead, at the speaker's terminals, each against the plain 3.0 dB step's:
#   jump       the rms, over the chord's whole period, of the difference between the steady sounds before and after a contact's move: every moment it could come at, counted alike. Its limit: the same for the louder of the two turned down 3.0 dB
#   left over  what the simulated turn has beyond a clean switch between those two steady sounds, its worst 1 ms in the 5 ms after each move (or up to the next). Its limit: the worst 1 ms, in the same stretch, of the louder of the two turned down 3.0 dB
NP = 1746; DT = P / NP; HOLD = 17; HURRY = os.environ.get("CT_HURRY", "1") == "1"; WIN = 0.005; MS = int(round(0.001 / DT))   # samples a period (96 kHz); periods a state stands before it is read (14 until 2026-12-26 left the mean of CJO moving by up to 1.0 mV a period)
rms1 = lambda x: np.sqrt(np.max(np.convolve(x * x, np.ones(MS), "valid")) / MS)
def cards(L):
    """the text of every .model and .subckt that the lines L use, and those use in turn, with every .param and .include"""
    d = {}; free = []
    for x in ("models.lib", "opamp_macro.lib"):
        t = [l for l in open(os.path.join(os.path.dirname(N.MODELS), x)).read().splitlines() if l.strip() and not l.lstrip().startswith("*")]; i = 0
        while i < len(t):
            w = re.split(r"[\s(]+", t[i].strip()); k = i + 1
            if w[0].lower() == ".subckt": k = next(j for j in range(i, len(t)) if t[j].lower().startswith(".ends")) + 1
            while k < len(t) and t[k].startswith("+"): k += 1
            if w[0].lower() in (".subckt", ".model"): assert w[1].upper() not in d, w[1]; d[w[1].upper()] = "\n".join(t[i:k])
            else: free.append("\n".join(t[i:k]))
            i = k
    o = {}; todo = list(L)
    while todo:
        for w in sorted(set(re.findall(r"[A-Za-z0-9_]+", todo.pop().upper())) & (d.keys() - o.keys())): o[w] = d[w]; todo.append(d[w])
    return [sorted(o.items()), free]
UP = int(os.environ.get("CT_UP", 4)); OS = int(os.environ.get("CT_OS", 4))   # the solver's and the output's step: 1 / (OS x 48 kHz). At 2 one sample on a clipped edge (35 V in 40 us) read up to 11 V off, 0.12 of the limit: ends_meet() found it
MEAN_N = 1   # periods of the chord the mean of a settled charge is taken over here (11, .2 s, in the whole amp)
PLANT_CPD0 = None   # the control: another value under the pad's leg, F
class Pair:
    def __init__(self, p, amp):
        self.S2, self.Y2, self.Q, self.M, self.W, self.kept = {}, {}, {}, {}, {}, None; self.p, self.amp, self.S, self.H = p, amp, {}, tail(master=10 if amp >= 10 else 5); self.end = [self.at(q) for q in (p, p + 1)]; self.op = np.zeros(len(PROBE)); self.info = {}
    at = staticmethod(lambda q: tuple(R[d][q] for d in "ABCD") + ((CF[q],),))
    def sub(self, st, **kw): return tuple(kw.get(d, v) for d, v in zip("ABCDE", st))
    def both(self, d): i = "ABCDE".index(d); a, b = self.end[0][i], self.end[1][i]; return min(a, b) if d != "E" else tuple(sorted({*a, *b}))
    def path(self, late, lag, up):
        """[(time, state before, state after, the decks that move)] of one turn"""
        a, b = self.end if up else self.end[::-1]; oth = [d for d in "ABCDE" if d != late]; o = []; st = a
        m, k = times(late, lag); mv = {}
        for t, ds, to in ((0.0, oth, "both"), (m, [late] if late else [], "both"), (TB, oth, "new"), (k, [late] if late else [], "new")): mv.setdefault((t, to), []).extend(ds)
        for (t, to), ds in sorted(mv.items()):
            ds = sorted(ds)
            t -= min(lag, 0.0)   # (a lag below 0: the deck goes ahead of the others; times count from the first contact)
            if ds: n = self.sub(st, **{d: self.both(d) if to == "both" else b["ABCDE".index(d)] for d in ds}); o.append((t, st, n, ds)); st = n
        return o
    def level(self, a, b, size=3.0):
        """what a plain change of level takes away at the speaker: the louder of two steady sounds less itself turned down by size dB, over one period"""
        return (1 - 10 ** (-size / 20)) * max((self.S[s] - self.S[s].mean() for s in (a, b)), key=np.std)
    def plain(self, d, up, size=3.0):
        """the state one plain step of deck d away from the turn's start, in the direction it moves there"""
        a, b = self.end if up else self.end[::-1]; i = "ABCD".index(d); g0 = GAIN[d](a[i]); s = size if GAIN[d](b[i]) >= g0 else -size; r1 = OHMS[d](g0 + s); r1 = OHMS[d](g0 - s) if r1 < N.RMIN else r1; assert abs(abs(GAIN[d](r1) - g0) - size) < 1e-6; return a, self.sub(a, **{d: r1})
    def movers(self, ds):
        """whose plain step a move is held to"""
        size = lambda k: abs(GAIN[k](self.end[1]["ABCD".index(k)]) - GAIN[k](self.end[0]["ABCD".index(k)])); return [max((x for x in ds if x != "E"), key=size)] if ds != ["E"] else ["B", "C", "D"]
    def there(self, a, b, d):
        """one plain 3.0 dB step of deck d where the move from a to b happens: down from the louder of the two, or, where that much isn't there to take away, up from the quieter"""
        i = "ABCD".index(d); hi, lo = (a, b) if GAIN[d](a[i]) >= GAIN[d](b[i]) else (b, a); r = OHMS[d](GAIN[d](hi[i]) - 3.0)
        return (hi, self.sub(hi, **{d: r})) if r >= N.RMIN else (lo, self.sub(lo, **{d: OHMS[d](GAIN[d](lo[i]) + 3.0)}))
    def hurry(self, calm):
        """the capacitors under the legs of decks A to C take up to 1.6 s to settle, and a sound at rest is read 0.25 s after the turn: between the times in calm each is bridged by a resistor that makes it settle in 20 ms. At rest their mean is 0
        (the chord comes in through capacitors), so the bridge moves nothing. It lets go slowly, over five periods: let go at once it left the ripple's value of that instant behind, up to 0.1 of the limit in every sound at rest (ends_meet() found it)"""
        o = [f"VHRY hry 0 PWL(0 0 " + " ".join(f"{a:.9g} 0 {a + 1e-4:.9g} 1 " + " ".join(f"{b - (1 - k / 12) * min(5 * P, (b - a) / 2):.9g} {(1 - k / 12) ** 2:.6g}" for k in range(13)) for a, b in calm) + ")"]
        for l in stage():
            w = l.split()
            if w[0] in ("CPD0", "CS1AGC", "CS1GC"): assert w[2] == "0"; o.append(f"BHRY{w[0]} {w[1]} 0 I = v({w[1]})*v(hry)*{farads(w[3]) / 0.020:.6g}")
        assert len(o) == 4 - (not D.CLIPS["Cpad"]); return o
    def run(self, seq, T, calm=(), put=None, lev=None):
        """seq = [(time, state)], the chord held: the speaker's voltage as a function of time. calm: when the capacitors may settle fast; put: [(time, volts)] added to the charge of the pair's capacitor CJO; lev: [(time, factor)] on the chord"""
        ev = {d: [(t, st["ABCDE".index(d)]) for t, st in seq] for d in "ABCDE"}
        for d in ev: ev[d] = [z for k, z in enumerate(ev[d]) if k == 0 or z[1] != ev[d][k - 1][1]]
        L = moving(stage(), ev) + [chord(self.amp)] + (self.hurry(calm) if HURRY and calm else []); step = lambda q: ("PWL(" if q and q[0][0] == 0 else "PWL(0 0 ") + " ".join(f"{x:.9g} {a:.9g} {x + TR:.9g} {b:.9g}" for (x, b), a in zip(q, [0.0] + [z[1] for z in q])) + ")"
        if PLANT_CPD0: k = [n for n, l in enumerate(L) if l.startswith("CPD0 ")]; assert len(k) == 1; L[k[0]] = " ".join([*L[k[0]].split()[:3], f"{PLANT_CPD0:g}"])
        if put: k = [n for n, l in enumerate(L) if l.startswith("CJO ")]; assert len(k) == 1; w = L[k[0]].split(); L[k[0]] = f"CJO {w[1]} xcjo {w[3]}"; L.append(f"VCJO xcjo {w[2]} {step(put)}")
        if lev: k = [n for n, l in enumerate(L) if "BTIN gaw 0 V = " in l]; assert len(k) == 1 and L[k[0]].endswith("*min(time/.02,1)"); L[k[0]] += "*(1+v(lev))"; L.append(f"VLEV lev 0 {step([(x, f - 1) for x, f in lev])}")
        if self.kept: k = [n for n, l in enumerate(L) if l.startswith("XS1B ")]; assert len(k) == 1; w = L[k[0]].split(); x, v, tau = self.kept; L[k[0]] = " ".join([w[0], "xkept", *w[2:]]); L.append(f"VKEPT xkept {w[1]} " + (f"EXP(0 {v:g} {x:.9g} 1e-4 {x + 1e-3:.9g} {tau:g})" if tau else f"PWL(0 0 {x:.9g} 0 {x + 1e-3:.9g} {v:g})"))   # (clip_lost.py's plant: a capacitor ahead of the last follower that takes on v V at x and keeps them, or loses them with tau)
        kept = os.path.join(OUT, "runs", hashlib.sha256(json.dumps([L, T, SETS, cards(L)] + ([OS] if OS != 2 else [])).encode()).hexdigest()[:20] + ".npz")   # (each run is kept under a hash of its deck, the model cards it uses and the solver's settings; the judging below isn't in it, so a changed judge simulates nothing again. A new run is rounded as a kept one is: the correction's steps are read from it and stand in the next deck)
        if os.path.exists(kept):
            k = np.load(kept); self.op = np.maximum(self.op, k["op"]); return self.heard(k["cw"].astype(float), k["q"].astype(float))
        t, v = solve(L, T, 1 / (OS * SR), PROBE + ("d3a", "jo1" if not put else "xcjo"), SETS); n = len(PROBE); self.op = np.maximum(self.op, np.abs(v[t > 0.05][:, :n]).max(0)); self.charge = (v[:, n] - v[:, n + 1]).astype(np.float32).astype(float); v[:, 0] = v[:, 0].astype(np.float32); os.makedirs(os.path.dirname(kept), exist_ok=True); np.savez(kept + ".new.npz", cw=v[:, 0].astype(np.float32), q=self.charge.astype(np.float32), op=np.abs(v[t > 0.05][:, :n]).max(0)); os.replace(kept + ".new.npz", kept)
        return self.heard(v[:, 0], self.charge)
    def heard(self, cw, charge):
        """(times, Clip's output, the speaker, the speaker with the driver's and the power amplifier's limits) on a grid UP times finer than the solver's. The limits make an edge of 35 V in 10 us out of a rounded one: on the solver's own 5 us grid what stood between two samples depended on where the run's grid lay, up to 3.6 V on that edge, 0.05 of the limit (2026-12-26, ends_meet() found it)"""
        n = len(cw); x = np.arange((n - 1) * UP + 1) / UP; cw = CubicSpline(np.arange(n), cw)(x); self.charge = np.interp(x, np.arange(n), charge); sr = UP * OS * SR
        return x / (OS * SR), cw, onward(lambda y, r: through(y, self.H, r), cw, sr), onward(driven, cw, sr) if self.amp >= 10 else None
    def steady(self, states):
        """one period of each state's steady sound, from the chord's phase 0"""
        todo = [st for st in dict.fromkeys(states) if st not in self.S]
        for k in range(0, len(todo), 16):
            b = todo[k:k + 16]; x = [0.0] + [(28 + HOLD * i) * P for i in range(1, len(b))]; T = (28 + HOLD * len(b)) * P + 0.01; t, cw, y, y2 = self.run(list(zip(x, b)), T, [(a + (0.021 if a == 0 else 1e-4), e - 3 * P) for a, e in zip(x, x[1:] + [T - 0.01])])
            for i, st in enumerate(b): e = (28 + HOLD * (i + 1) - 1) * P - P / 2; g = (np.floor(e / P) * P) + np.arange(NP) * DT - P * 0; self.S[st] = np.interp(g, t, y); self.Q[st] = np.interp(g, t, self.charge); self.still(self.Q[st].mean() - np.interp(g - P, t, self.charge).mean()); self.S2.update({st: np.interp(g, t, y2)} if y2 is not None else {}); c = np.interp(g, t, cw); self.info[st] = (db(c.std()), np.abs(c).max()); self.M[st] = float(c.mean()); self.W[st] = c
    def still(self, x):
        """the mean of CJO's charge is taken over MEAN_N whole periods of the chord (18.2 ms; every note of it is a multiple of 55 Hz): long enough only if the window a period earlier gives the same within 1 mV"""
        self.drift = max(getattr(self, "drift", 0.0), abs(x)); assert abs(x) < getattr(self, "still_v", 1e-3), f"CJO's mean isn't settled: {1e3 * x:.2f} mV from one period to the next"
    def jump(self, a, b): return float(np.sqrt(np.mean((self.S[a] - self.S[b]) ** 2)))
    def turns(self, plan, phases, right=False):
        """right: at every contact CJO, the pair's capacitor, is put on the charge it has in the steady sound after it (the ruling of 2026-12-26: its charge is the mean of the squashed chord, which playing moves just as a turn does); every other charge stays as the turn leaves it.
        the simulated turns: {(late, lag, up, phase): the speaker from the first contact on, on the period's grid}"""
        return self.each([[(w, ph) for w in plan[k:k + 6]] for ph in phases for k in range(0, len(plan), 6)], right)   # (short runs: the solver may stop in a long one, and starts over)
    def each(self, runs, right=False):
        """as turns(), the runs given: each a list of up to six (turn, moment)"""
        Y = {}
        for one_ in runs:
            seq = []; at = []; x = 28 * P + one_[0][1] * DT; was = one_[0][1]
            for (d, g, up), ph in one_:
                if ph != was: x += (ph - was) * DT; was = ph
                seq += ([(0.0, self.path(d, g, up)[0][1])] if not seq else [(x - 12 * P, self.path(d, g, up)[0][1])]) + [(x + t, n) for t, _, n, _ in self.path(d, g, up)]; at.append((d, g, up, x, ph)); x += 16 * P
            put = []; cur = seq[0][1]; v_ = 0.0
            for tt, n in seq[1:] if right else []: h = int(round((tt / P) % 1 * NP)) % NP; v_ += self.Q[n].mean() - self.Q[cur].mean() if PUT == "mean" else self.Q[n][h] - self.Q[cur][h]; cur = n; put.append((tt - EARLY, v_))
            t, _, y, y2 = self.run(seq, x - 8 * P, put=put, calm=[(0.021 if k == 0 else z[3] - 12 * P + 1e-4, z[3] - 2 * P) for k, z in enumerate(at)])
            for d, g, up, x, ph in at:
                w = x + np.arange(int(0.04 / DT)) * DT; Y[(d, g, up, ph)] = np.interp(w, t, y)
                if y2 is not None: self.Y2[(d, g, up, ph)] = np.interp(w, t, y2)
        return Y
    def left(self, y, path, ph):
        """for each move: what y has beyond the steady sound after it, worst 1 ms"""
        o = []
        for k, (t, a, b, _) in enumerate(path):
            i = int(round(t / DT)); e = int(round((min(WIN, path[k + 1][0] - t) if k + 1 < len(path) else WIN) / DT)); w = np.arange(i + 2, i + e); h = (w + ph) % NP; o.append(float(rms1(beyond(y[w], self.S[a][h], self.S[b][h], (w - i) * DT))))
        return o
PUT = os.environ.get("CT_PUT", "mean"); assert PUT in ("whole", "mean")   # what is put right of CJO's charge at a contact: only its mean; the ripple's value of that instant stays as the contact leaves it (2026-12-26). "whole", all of it, was the reading until then: by that measure CPD0 would have counted as playing-driven too
FIRST = float(os.environ.get("CT_FIRST", 1e-4))   # s after a contact
EARLY = float(os.environ.get("CT_EARLY", 0))   # s: CJO's charge set right that long before the contact instead of at it (a proof that the step itself does nothing)
def beyond(y, old, new, t):
    """what the speaker has beyond the settled sound after a contact, at the times t after it. In the first 0.1 ms only what lies outside the span between the old and the new sound counts (the family's rule, 2026-12-26: on a clipped wave's edge the amp's own lag leaves it between the two for some tens of microseconds)"""
    return np.where(t < FIRST, y - np.clip(y, np.minimum(old, new), np.maximum(old, new)), y - new)
def judge(q, d, g, up, Y, phases):
    """a turn's moves, each held to a plain 3.0 dB change of level at the speaker, from the louder of the two sounds down: [(jump, left over, that change's worst 1 ms from the first of the phases, None, when, the figure before: jump over a 3.0 dB step of
    the deck that moves)]. The first two judge"""
    pa = q.path(d, g, up); o = []; L = [q.left(Y[(d, g, up, ph)], pa, ph) for ph in phases]
    for k, (t, a, b, ds) in enumerate(pa):
        z = q.level(a, b); i = int(round(t / DT)); n = int(round((min(WIN, pa[k + 1][0] - t) if k + 1 < len(pa) else WIN) / DT)); w = np.arange(i + 2, i + n); W = [float(rms1(z[(w + ph) % NP])) for ph in phases]
        y = [q.there(a, b, x) for x in q.movers(ds)]; own = min((q.jump(*x) for x in y if x[0] in q.S and x[1] in q.S), default=np.inf); J = q.jump(a, b); o.append((J / float(np.sqrt(np.mean(z * z))), max(l[k] / x for l, x in zip(L, W)), W[0], None, t, J / own))
    return o
def moments(q, W, Y, phases):
    """every contact at every moment: [(left over, the turn and the contact, where its worst 1 ms begins in ms after the contact, the sample of the period it fell on)]"""
    o = []; m1 = int(round(1e-3 / DT))
    for d, g, up in W:
        pa = q.path(d, g, up)
        for k, (t, a, b, ds) in enumerate(pa):
            z = q.level(a, b); i = int(round(t / DT)); n = int(round((min(WIN, pa[k + 1][0] - t) if k + 1 < len(pa) else WIN) / DT)); w = np.arange(i + 2, i + n)
            for ph in phases: h = (w + ph) % NP; c = np.convolve(beyond(Y[(d, g, up, ph)][w], q.S[a][h], q.S[b][h], (w - i) * DT) ** 2, np.ones(m1) / m1, "valid"); o.append((float(np.sqrt(c.max()) / rms1(z[h])), ("all together" if d is None else f"deck {d} {'late' if g > 0 else 'early'}") + (" up" if up else " down") + f", {''.join(ds)} at {1e3 * t:.0f} ms", 1e3 * (int(c.argmax()) + 2) * DT, (ph + i) % NP, (d, g, up), k, ph))
    return o
def ideal(q, z):
    """the same contact as z (one of moments()' readings), made by an ideal switch: Clip's settled output on one circuit straight into that on the next at each of the turn's contacts, no charge left anywhere, through the same stages behind it. What it reads is the change of sound itself, not the stage's charges. Printed only, no verdict (2026-12-27)"""
    w, k, ph = z[4:7]; pa = q.path(*w); x = 28 * P + ph * DT; sr = UP * OS * SR; s = np.arange(int((x + 0.05) * sr)) / sr; n = (s / DT) % NP; f = lambda st: np.interp(n, np.arange(NP + 1), np.r_[q.W[st], q.W[st][0]]); c = f(pa[0][1])
    for t, _, b, _ in pa: c = np.where(s < x + t, c, f(b))
    y = np.interp(x + np.arange(int(0.04 / DT)) * DT, s, onward(driven, c, sr) if q.amp >= 10 else onward(lambda y, r: through(y, q.H, r), c, sr)); v = q
    if q.amp >= 10: v = copy.copy(q); v.S = q.S2
    return next(m[0] for m in moments(v, [w], {(*w, ph): y}, [ph]) if m[5] == k)
PLAN = [(d, g, up) for d in ("ABCDE" if any(CF) else "ABCD") for g in LAGS for up in (True, False)] + [(None, 0.0, True), (None, 0.0, False)]
def prepare(p, amp, moments):
    q = Pair(p, amp); st = [z for w in PLAN for t, a, b, _ in q.path(*w) for z in (a, b)]
    st += [z for w in PLAN for _, a, b, ds in q.path(*w) for x in q.movers(ds) for z in q.there(a, b, x)]; q.steady(st)
    ph = [int(round(k * NP / 8)) for k in range(8)] if amp >= 10 else [int(round(f * NP)) for f in (0.0, 0.31, 0.57, 0.83)[:moments]]; return q, ph, q.turns(PLAN, ph, amp >= 10)      # (hard: CJO on its new charge at every contact, as in screen(): what Clip's own charges leave; eight moments, even over the period; the clamped wave is nearly square, and the worst moment is a narrow one)
WHOLE = 0.87     # every contact the quick circuit reads at this or more is run in the whole amp, and that reading counts (the family's threshold). It read at most .048 above the quick one (64 contacts at 8-9, CPD0 5.5 uF, 2026-12-26)
SCREEN = 0.8      # what the driver's still curve and 26 V read as left over above this goes to the whole amp, which decides (whole())
NEAR = float(os.environ["CT_NEAR"]) if "CT_NEAR" in os.environ else None   # whole(): its eight moments 125 us apart around this one (a part of the chord's period; the peak scan() found) in place of an eighth of a period apart
def wfile(p, d, e=False, early=False): return os.path.join(OUT, f"whole_{p}_{d or 'all'}{'_early' if early else ''}{'_ends' if e else ''}{'' if NEAR is None else f'_near{NEAR:.4f}'}{'' if DOUBLE else '_bothlate'}_{N.src_hash()}.json")
def ohms(deck):
    """the resistances decks A to D go through, read back from the text of a deck as ngspice gets it"""
    return {d: sorted({round(1 / float(y), 3) for y in re.search(rf"(?m)^VZG{d} .*PWL\((.*)\)", deck)[1].split()[1::2]}) for d in "ABCD"}
PICK = float(os.environ.get("CT_PICK", 0.6))
def denser(q, W, o, right=True):
    """32 moments a period, .57 ms apart, in place of eight, for every turn that reads PICK of the pair's largest or more (CT_PICK=0: for all, the proof that none is missed). At eight, 2.27 ms apart, Clip 9-10 read .70 beside a peak of .88: what a contact leaves changes smoothly with the moment, over about a millisecond (2026-12-26)"""
    top = max(z[0] for z in o); ws = [w for w in W if max(z[0] for z in o if z[4] == w) >= PICK * top]; todo = [(w, int(round(k * NP / 32)) % NP) for k in range(32) if k % 4 for w in ws]
    v, y = seen(q, q.each([todo[k:k + 6] for k in range(0, len(todo), 6)], right))[1]; o2 = o + [z for w, ph in todo for z in moments(v, [w], y, [ph])]
    if PICK == 0:   # the proof: what a selection at .6 would have left out
        best = lambda o, w: max(z[0] for z in o if z[4] == w); cut = [(best(o2, w), best(o, w), w) for w in W if best(o, w) < 0.6 * top]; pk = max(z[0] for z in o2); m = max(cut, default=(0, 0, "none"))
        print(f"     all {len(W)} turns at 32 moments: the {len(cut)} that read under .6 of the largest at eight reach {m[0]:.3f} at most ({m[2]}, {m[1]:.3f} at eight), {m[0] / pk:.2f} of this pair's {pk:.3f}: {'the selection at .6 misses nothing' if m[0] < 0.9 * pk else 'THE SELECTION MUST GO LOWER'}", flush=True)
    return o2, len(ws)
def scan(q, o, right=True, steps=(8, 2)):
    """the peak between the moments: around the highest contact of either direction, and the next contact within 10 % of it, the moment is moved in steps of 83 and then 21 us, three to each side and on as long as it rises. The peak is the reading (the family's rule, 2026-12-26)"""
    out = []; at = lambda z: (z[4], z[5])
    for up in (True, False):
        s_ = sorted((z for z in o if z[4][2] == up), key=lambda z: -z[0]); top = [s_[0]] + [z for z in s_[1:] if at(z) != at(s_[0]) and z[0] >= 0.9 * s_[0][0]][:1]
        for z0 in top:
            z = z0; n_ = 0
            for step in steps:
                got = {0: z}; todo = [-3, -2, -1, 1, 2, 3]
                while todo:
                    Y = q.each([[(z[4], (z[6] + step * j) % NP) for j in todo[k:k + 6]] for k in range(0, len(todo), 6)], right); v, y = seen(q, Y)[1]; n_ += len(todo)
                    for j in todo: got[j] = next(m for m in moments(v, [z[4]], y, [(z[6] + step * j) % NP]) if m[5] == z[5])
                    b = max(got, key=lambda j: got[j][0]); lo, hi = min(got), max(got); todo = [b - 3, b - 2, b - 1] if b == lo and lo > -30 else [b + 1, b + 2, b + 3] if b == hi and hi < 30 else []
                z = got[b]
            out.append(z); print(f"     scan {'up' if up else 'down'}: {z0[0]:.3f} at moment {z0[6] / NP:.4f}, the peak {z[0]:.3f} at {z[6] / NP:.4f} ({z0[1]}; {n_} moments more)", flush=True)
    return sorted(out, reverse=True, key=lambda z: z[0])
def whole(p, d, g=5e-3, at_ends=False, check=False):
    """the hard chord in the whole amp, its transformer supply in (Gain, Master, Treble, Bass 10, Sag 0; 0.96 V peak at the jack, the hardest recording's): deck d late (None: all together), at eight moments even over the chord's period, up and down. The references are the steady states, each by itself, their last 0.2 s: that is
    11 periods of the chord and 12 of the mains, so it repeats. Judged: own (CJO put right at every contact, as screen()), jump, and whether it's gone 50 and 200 ms on, as gone(). Printed beside them: the turn as it is. THREADS runs at once. g below 0: the deck goes ahead of the others. check: only Clip's own charges, no verdict and nothing kept as one, for holding the quick circuit against. at_ends: the resistors at the ends that ends() found worst for this turn"""
    keep = {k: list(R[k]) for k in "ABCD"}; soft, h0, h1 = allowed(p)
    if at_ends: R.update(worst_ends(p, d))
    sys.path.insert(0, os.path.join(HERE, "../../tools")); import tran; from concurrent.futures import ThreadPoolExecutor
    C0 = 0.5; NC = int(round(11 * P * SR)); assert abs(NC - 11 * P * SR) < 1e-6 and abs(NC / SR * 60 - 12) < 1e-9; one = 1 - 10 ** -0.15; q = Pair(p, 10.0); pa = {u: q.path(d, g if d else 0.0, u) for u in (True, False)}; st = list(dict.fromkeys(z for x in pa.values() for _, a, b, _ in x for z in (a, b))); seen_ = []; seen_of = {}; END = pa[True][-1][0]
    X = [(C0 + k * 7 * P + (k // 2) * P / 8 if NEAR is None else C0 + k * 7 * P + ((NEAR - C0 / P) % 1) * P + (k // 2 - 3) * 12 * DT, k % 2 == 0) for k in range(16)]; assert NEAR is None or abs((X[6][0] / P - NEAR + 0.5) % 1 - 0.5) < 1e-6, 'the turns do not start where CT_NEAR says'; XG = [[(C0 + n * 22 * P + k * P / 8, u) for n, (k, u) in enumerate((k, u) for k in ks for u in (True, False))] for ks in (range(4), range(4, 8))]
    def sim(job):
        kept = os.path.join(OUT, "whole", hashlib.sha256(json.dumps([N.src_hash(), job, sorted(R.items()), CF, [hashlib.sha256(open(os.path.join(os.path.dirname(N.MODELS), f)).read().encode()).hexdigest() for f in ("models.lib", "opamp_macro.lib")], hashlib.sha256(np.asarray(hard(job[2])).tobytes()).hexdigest()], default=float).encode()).hexdigest()[:20] + ".npz")   # a stopped or repeated run goes on from what it had
        if os.path.exists(kept): seen_.append(json.loads(str(np.load(kept)["ohms_"]))); return {k: v for k, v in np.load(kept).items() if k != "ohms_"}
        o = sim2(job); os.makedirs(os.path.dirname(kept), exist_ok=True); np.savez(kept + ".part.npz", ohms_=json.dumps(seen_of[threading.get_ident()]), **{k: v.astype(np.float32) for k, v in o.items()}); os.replace(kept + ".part.npz", kept); return o
    def sim2(job):
        for n in range(3):   # a run that stalls at a contact is made again with 11 or 22 more periods ahead of it: the same sound and the same mains, another path of steps there; the periods are cut off after
            try: return {k: y[n * NC:] for k, y in sim1(job, n * NC / SR).items()}
            except RuntimeError as e:
                if "too small" not in str(e) or n == 2: raise
                print(f"     (stalled: {str(e)[:160]}; once more with {(n + 1) * NC / SR:.1f} s more ahead)", flush=True)
    def sim1(job, on):
        x_, hold, T, put = job; T += on; put = put and [(t + on, v) for t, v in put]; x_ = x_ if isinstance(x_[0], (int, float)) else [(x + on, u) for x, u in x_]
        sq = [(0.0, x_)] if isinstance(x_[0], (int, float)) else [(0.0, pa[True][0][1])] + [(x + t, m) for x, u in x_ for t, _, m, _ in pa[u]]; xs = [] if len(sq) == 1 else [x for x, _ in x_]
        calm = q.hurry([(0.021, C0 + on - 1.5 * P)] + [(a + END + hold, b - P) for a, b in zip(xs, xs[1:])]) if HURRY else []; ev = {k: [(t, z["ABCDE".index(k)]) for t, z in sq] for k in "ABCDE"}
        for k in ev: ev[k] = [z for i, z in enumerate(ev[k]) if i == 0 or z[1] != ev[k][i - 1][1]]
        def edit(t):
            L = t.splitlines(); i = [k for k, l in enumerate(L) if l.startswith("XBG ")]; j = [k for k, l in enumerate(L) if l.startswith("RBP1 ")]; assert len(i) == len(j) == 1; el = moving([l for l in L[i[0]:j[0]] if l.strip()], ev)
            if put: k = [n for n, l in enumerate(el) if l.startswith("CJO ")]; assert len(k) == 1; w = el[k[0]].split(); el[k[0]] = f"CJO {w[1]} xcjo {w[3]}"; el.append(f"VCJO xcjo {w[2]} PWL(0 0 " + " ".join(f"{t:.9g} {a:.9g} {t + 2e-6:.9g} {b:.9g}" for (t, b), a in zip(put, [0.0] + [z[1] for z in put])) + ")")
            x = "\n".join(L[:i[0]] + el + calm + L[j[0]:]) + "\n"; seen_.append(ohms(x)); seen_of[threading.get_ident()] = seen_[-1]; return x
        o = tran.run_segment(hard(T), dict(gain=10, master=10, treble=10, bass=10, shade=5, clip=6, sag=0, reverb=0), sr=SR, os_rate=4, probes=("spj", "sk", "pdc", "gaw", "d3a", "jo1"), supply="xfmr", source="jack", tag="whole", edit=edit); f = lambda k: np.asarray(o[k]); return dict(y=f("spj") - f("sk"), pdc=f("pdc"), gaw=f("gaw"), cjo=f("d3a") - f("jo1"))
    with ThreadPoolExecutor(THREADS) as ex:
        A = dict(zip(st, ex.map(sim, [(z, 0, C0 + 0.2 + 2e-3, None) for z in st]))); k0 = int(round(C0 * SR)); ref = lambda z, k, n="y": A[z][n][k0 + (np.asarray(k) - k0) % NC]
        half = [X[:8], [(x - 1.0, u) for x, u in X[8:]]]; puts = []   # the sixteen turns in two runs of eight; 1 s is 55 periods of the chord and 60 of the mains
        for z in half:
            put = []; cur = pa[True][0][1]; v_ = 0.0; puts.append(put)
            for x, u in z:
                for t, _, m, _ in pa[u]: h = int(round((x + t) * SR)); h = k0 + np.arange(NC) if PUT == "mean" else h; w_ = ref(m, k0 + np.arange(NC), "cjo"); n_ = int(round(P * SR)); assert abs(w_[n_:].mean() - w_[:-n_].mean()) < 1e-3, "CJO's mean isn't settled"; v_ += float((ref(m, h, "cjo") - ref(cur, h, "cjo")).mean()); cur = m; put.append((x + t, v_))
        jobs = [(z, 0.006, z[-1][0] + END + 0.012, p_) for ps_ in ([puts] if check else [puts, [None, None]]) for z, p_ in zip(half, ps_)] + ([] if check else [(z, 0.287, z[-1][0] + END + 0.287, None) for z in XG]); got_ = list(ex.map(sim, jobs)); cut = int(round((X[7][0] + END + 0.010) * SR)); assert cut < len(got_[0]["y"]) and cut / SR - 1.0 < X[8][0] - 1.0 - 4 * P
        join = lambda a, b: {k: np.r_[a[k][:cut], b[k][cut - SR:]] for k in a}; O = join(*got_[:2]); Y = O if check else join(*got_[2:4]); G = got_[4:]
    m1 = int(1e-3 * SR); r1 = lambda x: float(np.sqrt(np.convolve(x * x, np.ones(m1) / m1, "valid").max())); hp = lambda y: y - y.mean(); own, o = [], []
    for x, u in X:
        for i, (t, a, b, ds) in enumerate(pa[u]):
            k = int(round((x + t) * SR)) + 1; e = min(WIN, pa[u][i + 1][0] - t) if i + 1 < len(pa[u]) else WIN; m = np.arange(k, k + int(round(e * SR))); s = np.arange(k, k + int(round(2 * P * SR))); fa, fb = hp(ref(a, s)), hp(ref(b, s)); lou = a if fa.std() >= fb.std() else b; z = one * r1(ref(lou, m)); at = (u, (x / P) % 1, "".join(ds))
            own.append((r1(beyond(O["y"][m], ref(a, m), ref(b, m), (m - k + 1) / SR)) / z, *at)); o.append((r1(beyond(Y["y"][m], ref(a, m), ref(b, m), (m - k + 1) / SR)) / z, float(np.sqrt(np.mean((fa - fb) ** 2)) / (one * max(fa.std(), fb.std()))), *at))
    per = int(round(P * SR)); W = [np.arange(int(round(x * SR)) - 2 * per, int(round(x * SR))) for x, _ in X]; a_ = [pa[u][0][1] for _, u in X]; pre = max(r1(Y["y"][w] - ref(a, w)) / (one * r1(ref(a, w))) for w, a in zip(W, a_)); late_ = max(abs(float(Y["pdc"][w[-1]] - ref(a, w[-1], "pdc"))) for w, a in zip(W, a_)); swing = max(np.ptp(A[z]["pdc"][k0:]) / 2 for z in st)
    like = stimulus(Y["gaw"][k0:], k0)
    if check:
        R.update(keep); os.makedirs(OUT, exist_ok=True); f_ = wfile(p, d, at_ends, g < 0).replace("whole_", "check_"); json.dump(dict(yard=YARD, rows=own), open(f_, "w"), default=float); w = max(own)
        print(f"CHECK Clip {p}-{p + 1}, the whole amp, deck {d} {1e3 * g:+.0f} ms: own charges at most {w[0]:.4f} ({'up' if w[1] else 'down'}, {w[-1]}, moment {w[2]:.3f}); before a turn the run and its reference differ by {pre:.3f} of the limit at most; the pad's input is within {100 * like:.1f} % of clip_chord.txt; no verdict   netlist {N.src_hash()}", flush=True); return False
    n = int(round(2 * P * SR)); F = 1000 * 2 ** (np.arange(-14, 14) / 3); f = np.fft.rfftfreq(n, 1 / SR); third = lambda y: np.array([np.sum(np.abs(np.fft.rfft(y))[(f >= c * 2 ** (-1 / 6)) & (f < c * 2 ** (1 / 6))] ** 2) for c in F]); top = [(0, ""), (0, "")]
    for g_, xg in zip(G, XG):
        for x, u in xg:
            for i, (a, b, l) in enumerate(((0.050, 0.200, 1.0), (0.200, 0.285, 0.5))):
                for t in np.arange(a, b - n / SR / (2 if i == 0 else 1), 0.010):
                    k = int(round((x + END + t) * SR)) + np.arange(n); z, r0 = g_["y"][k], ref(pa[u][-1][2], k); aa, bb = third(hp(z)), third(hp(r0)); m = bb > bb.max() * 1e-3; lv = abs(db(z.std() / r0.std())); oc = np.abs(10 * np.log10(aa[m] / bb[m])); top[i] = max(top[i], (max(lv, oc.max()) / l, f"level {lv:.2f}, a third {oc.max():.2f} dB at {F[m][oc.argmax()]:.0f} Hz, {1e3 * t:.0f} ms, {'up' if u else 'down'}, moment {(x / P) % 1:.3f}"))
    w, l, j = max(own), max(o), max(o, key=lambda z: z[1]); lim = 1 if at_ends else DRAWN; soft = max(lim, soft); bad = w[0] > lim or j[1] > lim or max(top)[0] > 1; R.update(keep); os.makedirs(OUT, exist_ok=True); got = {k: sorted({v for x in seen_ for v in x[k]}) for k in "ABCD"}
    json.dump(dict(yard=YARD, own=w[0], left=l[0], allowed=soft, jump=j[1], gone=[z[0] for z in top], bad=bool(bad), ohms=got, rows=[[*x, *y] for x, y in zip(own, o)]), open(wfile(p, d, at_ends, g < 0), "w"), default=float); sd = lambda z: f"{'up' if z[-3] else 'down'}, {z[-1]}, moment {z[-2]:.3f}"
    print(f"{'FAIL' if bad else 'ok  '} Clip {p}-{p + 1}, the whole amp, {'all together' if d is None else f'deck {d} {abs(1e3 * g):.0f} ms ' + ('early' if g < 0 else 'late')}{', the resistors at their ends' if at_ends else ', the resistors as drawn'}, 8 moments each way   netlist {N.src_hash()}\n     own charges (CJO put right): {w[0]:.4f} of {lim} ({sd(w)}); the whole turn, CJO as it goes, {l[0]:.4f} ({sd(l)}; no verdict on this one chord: the recordings judge it); jump {j[1]:.4f} of {lim}"
          f"\n     played 3.0 dB harder (quick circuit; its input after the change is the reference's, sample by sample): {h0:.3f} at {p}, {h1:.3f} at {p + 1}\n     gone: from 50 ms {top[0][0]:.3f} of 1 dB ({top[0][1]}); from 200 ms {top[1][0]:.3f} of 0.5 dB ({top[1][1]})"
          f"\n     at rest: over the 36 ms before a turn the run and its reference differ by {pre:.3f} of the limit at most; the pad's capacitor stands at most {1e3 * late_:.2f} mV off its reference there (the chord moves it by {1e3 * swing:.1f} mV); the pad's input is within {100 * like:.1f} % of clip_chord.txt\n     in the decks as run / as drawn: " + "; ".join(f"{k} {' '.join(f'{v:.2f}' for v in got[k])} / {keep[k][p]:.2f} {keep[k][p + 1]:.2f}" for k in "ABCD"), flush=True); return bad
def worst_ends(p, d):
    """the resistors' ends that leave most over on the hard chord when deck d is 5 ms late, by the quick reading: tried are, for every move of both turns, the ends that make that move largest and those that make it smallest"""
    keep = {k: list(R[k]) for k in "ABCD"}; tried = {}
    for z in reach(p):
        if z[2][0] != d or z[2][1] != LAGS[0]: continue
        atends(p, z); v = {k: list(R[k]) for k in "ABCD"}; key = tuple(round(v[k][i], 3) for k in "ABCD" for i in (p, p + 1))
        if key not in tried:
            W = [(d, LAGS[0], u) for u in (True, False)]; q = Pair(p, 10.0); ph = [int(round(k * NP / 8)) for k in range(8)]; q.steady([x for w in W for _, a, b, _ in q.path(*w) for x in (a, b)]); Y = q.turns(W, ph, True); u, y = seen(q, Y)[1]
            tried[key] = (max(x[1] for w in W for x in judge(u, *w, y, ph)), v); print(f"     Clip {p}-{p + 1}, deck {d} late, ends {len(tried)}: the quick reading leaves {tried[key][0]:.3f} over; A {key[0]:g} {key[1]:g}, B {key[2]:g} {key[3]:g}, C {key[4]:g} {key[5]:g}, D {key[6]:g} {key[7]:g}", flush=True)
        R.update({k: list(keep[k]) for k in "ABCD"})
    return max(tried.values(), key=lambda t: t[0])[1]
def screened(p, clamp, e=False):
    """hard, the driver's still curve and the power amplifier's 26 V only screen: above SCREEN the whole amp must have read that turn, and it decides"""
    bad = 0
    for d, x in clamp.items():
        if x <= SCREEN: continue
        w = wfile(p, d, e); r = json.load(open(w)) if os.path.exists(w) else None; ko = r is None or r["bad"]; bad += ko; print(f"     {'deck ' + d + ' late' if d else 'all together'}: with the driver's curve and 26 V {x:.2f} is left over; " + (f"the whole amp reads {r['own']:.3f}{' FAIL' if ko else ''}" if r else f"FAIL until the whole amp has read it (clip_turn.py whole {p} --deck {d or 'all'}{' --ends' if e else ''})"), flush=True)
    return bad
def harder(p, dB=3.0):
    """what the hard chord itself leaves over with Clip standing still at p: 3.0 dB softer before the moment, the plain test chord from then on, on the turn's yardstick (the ruling of 2026-12-26), at every moment a contact of a turn falls on (eight for the first; the later ones 5, 20 and 25 ms on). Its input after the change and its
    reference are, sample by sample, the turn's own, so only the amp's memory is left. Kept until the circuit changes"""
    f = os.path.join(OUT, f"harder_{p}.json"); j = json.load(open(f)) if os.path.exists(f) else {}
    if j.get("src") == N.src_hash() + WAVE_ID(): return j["left"]
    q = Pair(min(p, 9), 10.0); st = Pair.at(p); q.steady([st]); lo = 10 ** (-dB / 20); t, _, _, y = q.run([(0.0, st)], 34 * P, calm=[(0.021, 28 * P)], lev=[(0.0, lo)]); g = 32 * P + np.arange(NP) * DT; S0 = np.interp(g, t, y); m0 = float(np.interp(g, t, q.charge).mean()); S = q.S2[st]; w = np.arange(2, int(WIN / DT)); z = (S - S.mean()) * (1 - 10 ** -0.15); o = []; M = sorted({(int(round(k * NP / 8)) + int(round(t / DT))) % NP for k in range(8) for t in (0.0, LAGS[0], TB, TB + LAGS[0])})
    for n in range(0, len(M), 8):
        X = [((32 + 14 * k) * P + m * DT, m) for k, m in enumerate(M[n:n + 8])]; lev = [(0.0, lo)] + [v for x, _ in X for v in ((x, 1.0), (x + 2 * P, lo))]; calm = [(0.021, X[0][0] - 2 * P)] + [(a + 3 * P, b - 2 * P) for (a, _), (b, _) in zip(X, X[1:])]
        t, _, _, y = q.run([(0.0, st)], X[-1][0] + 2 * P, calm=calm, lev=lev)
        for x, m in X: h = (w + m) % NP; o.append(float(rms1(beyond(np.interp(x + w * DT, t, y), S0[h], S[h], w * DT)) / rms1(z[h])))
    json.dump(dict(src=N.src_hash() + WAVE_ID(), left=max(o), all=dict(zip(map(str, M), o)), cjo=float(q.Q[st].mean()) - m0), open(f, "w")); return max(o)
def WAVE_ID(): import hashlib; return f"/{FIRST:g}/24/" + hashlib.sha256(open(WAVE, "rb").read()).hexdigest()[:6]
def allowed(p):
    """the whole turn's limit: the old one, or what the chord leaves when it's played 3.0 dB harder, the smaller figure of the turn's two positions"""
    a, b = harder(p), harder(p + 1); return max(DRAWN, min(a, b)), a, b
def dragged(p, up, dB=3.0):
    """how far the mean of CJO's charge moves with Clip standing still at p when the hard chord gets 3.0 dB louder, V: up from it, or up to it. Kept until the circuit changes"""
    f = os.path.join(OUT, f"dragged_{p}_{'from' if up else 'to'}.json"); j = json.load(open(f)) if os.path.exists(f) else {}
    if j.get("src") == N.src_hash() + WAVE_ID(): return j["cjo"]
    q = Pair(min(p, 9), 10.0); st = Pair.at(p); q.steady([st]); t, *_ = q.run([(0.0, st)], 34 * P, calm=[(0.021, 28 * P)], lev=[(0.0, 10 ** ((dB if up else -dB) / 20))]); m = [float(np.interp(k * P + np.arange(NP) * DT, t, q.charge).mean()) for k in (31, 32)]; q.still(m[1] - m[0]); v = float(q.Q[st].mean()) - m[1]
    json.dump(dict(src=N.src_hash() + WAVE_ID(), cjo=v), open(f, "w")); return v
def playing(q):
    """is the mean of CJO's charge playing's, so that it may be put right? The hard chord 3.0 dB louder must move it at least as far as the turn does, over the levels the turn itself covers there: at the position where the pair hears the chord quieter up from it, where it hears it louder up to it (the ruling of
    2026-12-26). (the turn's movement, up from, up to, V, and the two positions)"""
    lo, hi = sorted((q.p, q.p + 1), key=lambda k: GAIN["A"](R["A"][k])); return abs(q.Q[q.end[0]].mean() - q.Q[q.end[1]].mean()), abs(dragged(lo, True)), abs(dragged(hi, False)), lo, hi
PLANT_TURNS = (("C", LAGS[0], True), ("C", -LAGS[0], True))   # the turns of 9-10 on which a small CPD0 leaves most
def meanrule():
    """the control of the rule that only the mean of a playing-driven charge may be put right (2026-12-26). CPD0 has no mean, only ripple: its error has to stay in, so a small enough one has to fail at Clip 9-10. A step in CJO's charge that only Clip makes has to fail the rule at 10-11. The turn as it is has to pass there"""
    global PLANT_CPD0
    bad = 0; ph = [int(round(k * NP / 8)) for k in range(8)]
    def one(p, w): q = Pair(p, 10.0); q.steady([z for _, m, n, _ in q.path(*w) for z in (m, n)]); v, y = seen(q, q.turns([w], ph, True))[1]; return q, max(moments(v, [w], y, ph))
    say = lambda z: f"{z[0]:.3f} ({z[1]}, moment {z[3] / NP:.3f})"
    top = 0.0
    for c in (5.5e-6, 3.3e-6, 2.2e-6):   # smaller until one is over: if even 2.2 uF isn't, the reading doesn't see this capacitor
        PLANT_CPD0 = c; q, z = max((one(9, (d, g, u)) for d, g, u in PLANT_TURNS), key=lambda x: x[1][0]); top = z[0]; print(f"{'ok  ' if top > DRAWN else '    '} planted, CPD0 at {1e6 * c:.1f} uF, Clip 9-10: it reads {say(z)}{'' if top > DRAWN else ', not over; smaller'}", flush=True)
        if top > DRAWN: break
    PLANT_CPD0 = None; ko = top <= DRAWN; bad += ko
    if ko: print(f"FAIL no value of CPD0 down to 2.2 uF is over {DRAWN:.2f}: the reading doesn't see it", flush=True)
    q, z = one(10, ("B", LAGS[0], True)); mv, a, b, lo, hi = playing(q); ok = z[0] <= DRAWN and mv <= min(a, b); bad += not ok
    print(f"{'ok  ' if ok else 'FAIL'} the turn as it is, Clip 10-11: it reads {say(z)}; the mean of CJO's charge moves {1e3 * mv:.1f} mV with the turn, {1e3 * a:.1f} and {1e3 * b:.1f} mV with the chord 3.0 dB louder; the mean over {MEAN_N} period moves by {1e3 * q.drift:.3f} mV from one period to the next (1 allowed)", flush=True)
    x = min(a, b) - mv + 1e-3; st = q.end[1]; m = []
    for s_ in (x, -x): t, *_ = q.run([(0.0, st)], 34 * P, calm=[(0.021, 28 * P)], put=[(0.001, s_)]); m.append(abs(float(np.interp(32 * P + np.arange(NP) * DT, t, q.charge).mean()) - q.Q[q.end[0]].mean()))
    ko = max(m) <= min(a, b) or min(m) > mv; bad += ko; print(f"{'FAIL' if ko else 'ok  '} planted, a step of {1e3 * x:.0f} mV on CJO that only Clip makes, Clip 10-11: the turn then moves {1e3 * max(m):.1f} mV, more than the chord's {1e3 * min(a, b):.1f}, and has to fail", flush=True)
    print(f"clip_turn meanrule: {'FAIL' if bad else 'PASS'}, {bad} of 3 rows wrong   netlist {N.src_hash()}"); return bad
def ends_meet(p):
    """is the reading the same wherever a turn stands in its run? One turn first and last of six, every contact, two moments: within 0.02 of the limit, or nothing here is to be believed (2026-12-26: the last of six read up to 0.8 too high)"""
    w = ("E", LAGS[0], False); o = [("A", LAGS[0], True), ("B", LAGS[0], True), ("C", LAGS[0], False), ("D", LAGS[0], True), ("B", -LAGS[0], False)]; ph = [0, int(round(NP / 2))]; q = Pair(p, 10.0); q.steady([z for v in (w, *o) for _, a, b, _ in q.path(*v) for z in (a, b)]); a, b = ([z[0] for z in moments(v, [w], y, ph)] for v, y in (seen(q, q.turns(x, ph, True))[1] for x in ([w, *o], [*o, w])))
    x = max(abs(m - n) for m, n in zip(a, b)); print(f"{'FAIL' if x > 0.02 else 'ok  '} planted, one turn first and last of six in a run, Clip {p}-{p + 1}: {' '.join(f'{m:.3f}' for m in a)} and {' '.join(f'{n:.3f}' for n in b)}, at most {x:.3f} of the limit apart (0.02 allowed)   netlist {N.src_hash()}", flush=True); return x > 0.02
def screen(P_, info=False, deck=None):
    """the gate for a new ladder or a change in the stage, before anything slow: the hard chord behind the driver's still curve and 26 V, every deck 5 ms late and 5 ms early and all together, both ways, eight moments each, with CJO put right at every contact: what Clip's own capacitors leave. Limit .95 (the first
    reading of the ruling of 2026-12-26). Put right is only the mean of its charge, and only if the chord getting 3.0 dB louder moves that at least as far as the turn does (playing()): then it's playing's, not Clip's. What a contact leaves of a capacitor's ripple is Clip's own and stays in. The second reading, the turn as it is, is judged on the four recordings, moment by moment, by the engine's reading (DESIGN.md, "Turning Clip"):
    on one built chord it hangs on whether a single narrow peak falls just after the contact. info: that reading on this chord all the same, beside the harder chord at the same moments, to find causes. It judges nothing"""
    global FIRST
    assert not planted()
    if causal(): return 1
    if ends_meet(P_[0]): return 1
    W = [(d, g, up) for d in ("ABCDE" if any(CF) else "ABCD") for g in (LAGS[0], -LAGS[0]) for up in (True, False)] + [(None, 0.0, True), (None, 0.0, False)]; bad = 0; ph = [int(round(k * NP / 8)) for k in range(8)]
    if deck: W = [w for w in W if w[0] == deck]   # one deck only, to hold one step of the solver against another
    for p in P_:
        q = Pair(p, 10.0); q.steady([z for w in W for _, m, n, _ in q.path(*w) for z in (m, n)]); *by, lo, hi = playing(q); mv, *by = (1e3 * z for z in by); mine = mv > min(by)
        def one(right):
            global FIRST
            v, y = seen(q, q.turns(W, ph, right))[1]; o = moments(v, W, y, ph); keep = FIRST; FIRST = 0.0; old = max(moments(v, W, y, ph)); FIRST = keep; return o, old
        o, old = one(True); first = max(z[0] for z in o); o, nw = denser(q, W, o); o += scan(q, o); o.sort(key=lambda z: -z[0]); n = sum(z[0] > DRAWN for z in o); bad += n + mine; say = lambda z: f"{z[0]:.3f} ({z[1]}, moment {z[3] / NP:.3f}, {z[2]:.2f} to {z[2] + 1:.2f} ms after it)"
        print(f"{'FAIL' if n or mine else 'ok  '} Clip {p}-{p + 1}, Clip's own charges on the hard chord: {n} of {len(o)} readings over {DRAWN:.2f}, largest {say(o[0])}, {say(o[1])}, {say(o[2])}; an ideal switch at the largest one's moment reads {ideal(q, o[0]):.3f} (printed only); at the eight moments {first:.3f}, with the first 0.1 ms counted in full {old[0]:.3f} there; {nw} of {len(W)} turns read at 32 moments; the mean of CJO's charge moves {mv:.0f} mV with the turn, {by[0]:.0f} mV with the chord 3.0 dB louder than this one at {lo} and {by[1]:.0f} mV with the chord coming up to this one by 3.0 dB at {hi}: a charge of Clip's own would be caught from {max(0.0, min(by) - mv):.0f} mV; its mean over {MEAN_N} period of the chord moves by {1e3 * q.drift:.3f} mV at most from one period to the next{' (so it is Clip' + chr(39) + 's own and may not be put right)' if mine else ''}{f'; only deck {deck} early and late' if deck else ''}; solver step {1e6 * DT * 2 / OS:.1f} us   netlist {N.src_hash()}", flush=True)
        near = [z for z in o if z[0] >= WHOLE]; print(f"     for the whole amp ({WHOLE:.2f} or more; it decides, over or under): {'; '.join(say(z) for z in near[:12]) or 'none'}", flush=True)
        if info:
            o = sorted(one(False)[0], key=lambda z: -z[0]); mm = {}
            for z in o: mm[z[3]] = max(mm.get(z[3], (0.0,)), z)
            H = []
            for k in (p, p + 1): harder(k); H.append(json.load(open(os.path.join(OUT, f"harder_{k}.json")))["all"])
            both = [(m, mm[m], H[0][str(m)], H[1][str(m)]) for m in sorted(mm)]; print(f"     the turn as it is (no verdict): largest {say(o[0])}; the chord 3.0 dB louder {max(H[0].values()):.3f} at {p}, {max(H[1].values()):.3f} at {p + 1}; over .95 and over the smaller of the two at the same moment: {sum(z[0] > max(DRAWN, min(a, b)) for _, z, a, b in both)} of {len(both)} moments\n" + "\n".join(f"       {m / NP:.3f}   {z[0]:.3f}   {a:.3f}   {b:.3f}   {z[1]}, {z[2]:.2f} ms after it" for m, z, a, b in both), flush=True)
    print(f"clip_turn screen: {'FAIL' if bad else 'PASS'}, {bad} readings over in {len(P_)} pairs   netlist {N.src_hash()}"); return bad
def gone(P_, late=(None,)):
    """is a turn gone as fast as a loud chord has to be: at the speaker, against the settled sound after it, the level and every third octave within 30 dB of the loudest, over two of the chord's periods: 1 dB from 50 ms after the last contact, 0.5 dB from 200 ms. The hard chord, eight moments, both ways"""
    F = 1000 * 2 ** (np.arange(-14, 14) / 3); n = 2 * NP; f = np.fft.rfftfreq(n, DT); third = lambda y: np.array([np.sum(np.abs(np.fft.rfft(y))[(f >= c * 2 ** (-1 / 6)) & (f < c * 2 ** (1 / 6))] ** 2) for c in F]); bad = 0
    for p in P_:
        for d in late:
            q = Pair(p, 10.0); W = [(d, LAGS[0] if d else 0.0, up) for up in (True, False)]; q.steady([z for w in W for _, a, b, _ in q.path(*w) for z in (a, b)]); top = [(0, ""), (0, "")]; full = (0, "")
            for ks in ((0, 1), (2, 3), (4, 5), (6, 7)):
                seq = []; x = 30 * P; at = []; calm = []
                for k in ks:
                    for w in W: pa = q.path(*w); x0 = x + int(round(k * NP / 8)) * DT; seq += ([(0.0, pa[0][1])] if not seq else []) + [(x0 + t, b) for t, _, b, _ in pa]; calm.append(((calm and at[-1][0] + 0.29) or 0.021, x0 - 2 * P)); at.append((x0 + pa[-1][0], pa[-1][2], k, w[2], pa, x0)); x += 26 * P
                t, _, _, y = q.run(seq, at[-1][0] + 0.29, calm=calm)
                for e, st, k, up, pa, x0 in at:
                    h = np.arange(int(round(x0 / DT)) + 2, int(round((x0 + 0.080) / DT))); c = np.zeros(len(h))   # a clean switch between the settled sounds
                    for i, (t_, a, b, _) in enumerate(pa): u = h * DT >= x0 + t_; c[u] = q.S2[b][h[u] % NP]
                    lou = max((q.S2[z].std() for z in {pa[0][1], st})); full = max(full, (float(np.sqrt(np.mean((np.interp(h * DT, t, y) - c) ** 2)) / ((1 - 10 ** -0.15) * lou)), f"{'up' if up else 'down'}, moment {k}"))
                    for i, (h0, h1, l) in enumerate(((0.050, 0.200, 1.0), (0.200, 0.285, 0.5))):
                        for h in np.arange(h0, h1 - n * DT / 2 if i == 0 else h1 - n * DT, 0.010):
                            g = e + h + np.arange(n) * DT; r0 = q.S2[st][(np.round(g / DT)).astype(int) % NP]; z = np.interp(np.round(g / DT) * DT, t, y); A, B = third(z - z.mean()), third(r0 - r0.mean()); m = B > B.max() * 1e-3; lv = abs(db(z.std() / r0.std())); oc = np.abs(10 * np.log10(A[m] / B[m])); u = max(lv, oc.max()) / l
                            top[i] = max(top[i], (u, f"level {lv:.2f}, a third {oc.max():.2f} dB at {F[m][oc.argmax()]:.0f} Hz, {1e3 * h:.0f} ms, {'up' if up else 'down'}, moment {k}"))
            ko = max(top[0][0], top[1][0]) > 1; bad += ko; print(f"{'FAIL' if ko else 'ok  '} Clip {p}-{p + 1}, {'all together' if d is None else f'deck {d} late'}: from 50 ms {top[0][0]:.3f} of 1 dB ({top[0][1]}); from 200 ms {top[1][0]:.3f} of 0.5 dB ({top[1][1]}); left over as rms over the 80 ms from the first contact, on the plain 3.0 dB change (no verdict): {full[0]:.3f} ({full[1]})", flush=True)
    print(f"clip_turn gone: {'FAIL' if bad else 'PASS'}, {bad} turns over   netlist {N.src_hash()}"); return bad
def pair(p, moments):
    rows = []; bad = 0
    for amp, how in AMPS:
        q, ph, Y = prepare(p, amp, moments); mid = tuple(q.both(d) for d in "ABCDE"); e = [q.info[z] for z in q.end]; l, pk = q.info[mid]; lo, hi = sorted(z[0] for z in e); dl = max(l - hi, 0) + min(l - lo, 0); dp = db(pk / max(z[1] for z in e)); over = 0; top = []; clamp = {}
        for d, g, up in PLAN:
            oo = [judge(v, d, g, up, y, ph) for v, y in seen(q, Y)]; o = [z for x in oo for z in x]; J = max(o, key=lambda z: z[0]); L = max(oo[0], key=lambda z: z[1]); clamp[d] = max(clamp.get(d, 0), *(z[1] for x in oo[1:] for z in x), 0); ko = J[0] > DRAWN or L[1] > DRAWN; over += ko; top.append((J[0], L[1], d, g, up)); rows.append(dict(amp=amp, deck=d, lag=g, up=up, jump=J[0], at=J[4], left=L[1], jump_deck=max(z[5] for z in o)))
        a, b = (max(top, key=lambda z: z[k]) for k in (0, 1)); ko = abs(dl) > 1 or dp > 1 or over or q.op[1:].max() > OPMAX; bad += bool(ko); nm = lambda z: "all together" if z[2] is None else f"deck {z[2]} {1e3 * z[3]:.0f} ms late"; nm2 = lambda z: f"{nm(z)}, {'up' if z[4] else 'down'}"; to = max(z[0] for z in top if z[2] is None)
        print(f"{'FAIL' if ko else 'ok  '} Clip {p}-{p + 1}, {how} chord: bridged {dl:+.2f} dB outside the two, peak {dp:+.2f}; of a plain 3.0 dB change of level at the speaker: jump {a[0]:.2f} ({nm2(a)}), left over {b[1]:.2f} ({nm2(b)}), {over} of {len(PLAN)} turns over; all together {to:.2f} (per deck, as before: jump {max(x['jump_deck'] for x in rows if x['amp'] == amp and 'deck' in x):.2f}); op-amps to {q.op[1:].max():.1f} V", flush=True)
        bad += screened(p, clamp)
        rows.append(dict(amp=amp, bridged=dl, peak=dp, op=[float(x) for x in q.op], over=int(over)))
    return dict(src=N.src_hash(), yard=YARD, moments=moments, bad=bad, rows=rows)
TOL = 0.001 + 25e-6 * 45      # the ladders' resistors and the fixed ones they work against (0805 thin film): 0.1 %, and 25 ppm/C from 25 to 70 C, each its own way
DRAWN = 0.95    # what a turn may read, of the plain 3.0 dB change, with the resistors as drawn (the rest of the limit is for their ends, where it may read 1)
RC = 0.05       # a contact at the end of its life (Grayhill's sheet, series 71: 50 milliohm at most, 20 new): it may lie in either position's path and not in the other's. The wires lie in both
def pushed(d, a, b, s):
    """deck d's two resistances with every resistor of its chain, and the fixed one it works against, at the end of its tolerance, and the contact worn in one of the two positions, in the way that takes the step from a to b furthest in direction s: (a, b, the step in dB)"""
    F = dict(A=_c["R0"], B=_c["R0s"], C=_c["Rg"], D=_c["Rd"] + _c["Rc"])[d]; lo0, hi0 = sorted((a, b)); o = []
    for u in (TOL, -TOL):
        for c in ((0, RC), (RC, 0)): lo = lo0 * (1 - u); hi = lo + (hi0 - lo0) * (1 + u); fx = F * (1 - u); r = {lo0: (lo + c[0]) * F / fx, hi0: (hi + c[1]) * F / fx}; o.append((s * (GAIN[d](r[b]) - GAIN[d](r[a])), r[a], r[b]))
    x, ra, rb = max(o); return (ra, rb, s * x) if a != b else (a, b, 0.0)
def reach(p):
    """each single move of each turn of the pair p, the resistors either way: (dB with them at the worse ends, dB as drawn, turn, way, from, to)"""
    q = Pair.__new__(Pair); q.end = [Pair.at(p), Pair.at(p + 1)]
    return [(abs(sum(pushed(d, a[i], b[i], s)[2] for i, d in enumerate("ABCD") if a[i] != b[i])), abs(sum(GAIN[d](b[i]) - GAIN[d](a[i]) for i, d in enumerate("ABCD"))), w, s, a, b) for w in PLAN for _, a, b, ds in q.path(*w) for s in (1, -1)]
def merged(p):
    """the same for a deck early or late while all the others go over at once, joining and parting in one: how long the contacts of a real switch stay joined nobody states, and a fast hand shortens it"""
    a, b = Pair.at(p), Pair.at(p + 1); o = []
    for k, d in enumerate("ABCD"):
        mid = [b[i] if i != k else a[i] for i in range(4)], [a[i] if i != k else b[i] for i in range(4)]
        for m, n in ((a, mid[0]), (mid[0], b), (a, mid[1]), (mid[1], b)):
            for s in (1, -1): o.append((abs(sum(pushed(e, m[i], n[i], s)[2] for i, e in enumerate("ABCD") if m[i] != n[i])), abs(sum(GAIN[e](n[i]) - GAIN[e](m[i]) for i, e in enumerate("ABCD"))), d))
    return o
def worst(p): return [max((z for z in reach(p) if z[2] == w), key=lambda z: z[0]) for w in PLAN if w[0] in ("A", "B", "C", "D") and w[1] == LAGS[0]]
def atends(p, z):
    """put the chains' resistors at the ends that make the move z largest"""
    _, _, _, s, a, b = z
    for i, d in enumerate("ABCD"):
        x, y = R[d][p], R[d][p + 1]; dirn = s if (a[i], b[i]) == (x, y) else -s if (a[i], b[i]) == (y, x) and x != y else 1; R[d][p], R[d][p + 1], _ = pushed(d, x, y, dirn)
def ends():
    """the resistors at the worse ends of their tolerance. Quiet playing, where nothing takes anything off a step, by calculation, all ten pairs: every contact's move as the sum of the steps of the decks that move in it. In the circuit, at every loudness,
    2-3 and 3-4: for each deck that may be late, the chains at the ends that make its turn's largest move largest"""
    bad = 0; one = 1 - 10 ** -0.15; nm = lambda w: f"deck {w[0]} 5 ms late, {'up' if w[2] else 'down'}"; keep = {d: list(R[d]) for d in "ABCD"}
    for p in range(D.CLIP_TOP):
        for o, how in ((reach(p), "contact by contact"), (merged(p), "each deck early or late, the others at once")):
            m = max(o, key=lambda z: z[0]); n = max(z[1] for z in o); J, J0 = ((1 - 10 ** (-x / 20)) / one for x in (m[0], n)); ko = J > 1 or J0 > DRAWN; bad += ko; print(f"{'FAIL' if ko else 'ok  '} Clip {p}-{p + 1}, quiet, calculated, {how}: the largest move {n:.3f} dB, {J0:.3f} of the limit ({DRAWN} allowed), at the resistors' ends {m[0]:.3f} dB, {J:.3f} (1)")
    for p in (2, 3):
        for amp, how in AMPS:
            top = []; clamp = {}
            for z in worst(p):
                w = z[2]; atends(p, z); q = Pair(p, amp); ph = [int(round(k * NP / 8)) for k in range(8)] if amp >= 10 else [0, int(0.31 * NP)]; q.steady([z for _, m, n, _ in q.path(*w) for z in (m, n)]); Y = q.turns([w], ph, amp >= 10)
                for i, (v, y) in enumerate(seen(q, Y)):
                    for z in judge(v, *w, y, ph):
                        top.append((z[0], 0 if i else z[1], w))
                        if i: clamp[w[0]] = max(clamp.get(w[0], 0), z[1])
                R.update({d: list(keep[d]) for d in "ABCD"})
            j = max(top, key=lambda z: z[0]); l = max(top, key=lambda z: z[1]); ko = j[0] > 1 or l[1] > 1; bad += ko
            print(f"{'FAIL' if ko else 'ok  '} Clip {p}-{p + 1}, {how}, in the circuit at the resistors' ends: jump {j[0]:.3f} ({nm(j[2])}), left over {l[1]:.3f} ({nm(l[2])})", flush=True); bad += screened(p, clamp, True)
    print(f"clip_turn ends: {'FAIL' if bad else 'PASS'}, resistors {100 * TOL:.3g} % with the heat, contacts {1e3 * RC:g} milliohm   netlist {N.src_hash()}"); return bad
def control(P_):
    """can the reading be wrong? Changes of level at the speaker, which is what the rule names: the steady sound of both ends of a pair, and of the loudest and the quietest state a late turn passes through, turned down and up behind the last ceiling. Larger ones read larger, 2.75 dB passes, 3.25 fails. A click of 1.1 times the limit on a clean switch (the steady sounds, spliced where the contacts move) is caught, at the contact or 2 ms after, either sign,
    and one of 0.5 isn't. On the simulated turn, which has its own remainder, the click is caught in the sign that adds to it"""
    bad = 0; Z = (2.0, 2.5, 2.75, 3.0, 3.25); c = np.exp(-np.arange(10 * MS) * DT / 0.001); c /= rms1(c)
    for p in P_:
        for amp, how in AMPS:
            q, ph, Y = prepare(p, amp, 1); steps = []
            mid = [z for w in PLAN for _, a, b, _ in q.path(*w) for z in (a, b)]; tot = lambda z: sum(GAIN[d](z["ABCD".index(d)]) for d in "ABCD"); at = list(dict.fromkeys([*q.end, max(mid, key=tot), min(mid, key=tot)]))
            for a in at:
                for i, d in ((3, "D"),):
                    for s in (1, -1):
                        b = a if s < 0 or OHMS[d](GAIN[d](a[i]) + Z[-1]) >= N.RMIN else q.sub(a, **{d: OHMS[d](GAIN[d](a[i]) - Z[-1] - 0.01)}); r = [(z, OHMS[d](GAIN[d](b[i]) + s * z)) for z in Z]; r = [(z, b, q.sub(b, **{d: x}), s) for z, x in r if x >= N.RMIN]
                        if len(r) > 1: steps.append(r)
            q.steady([x for r in steps for _, a, b, _ in r for x in (a, b)]); up_ = []; low, high = 9, 0; n = {1: 0, -1: 0}
            # (not a control) a 3.25 dB step of deck D in the circuit: the second ceiling stands behind that deck and squashes it, so the speaker gets less than 3.25 dB
            ds = [(abs(db(q.S[a].std() / q.S[b].std())), q.jump(a, b) / q.level(a, b).std()) for r in steps for z, a, b, _ in r if z == Z[-1]]; steps = []
            for a in at:
                for sg in (1, -1):
                    r = []
                    for z in Z: k = ("level", a, sg * z); q.S[k] = q.S[a].mean() + (q.S[a] - q.S[a].mean()) * 10 ** (sg * z / 20); r.append((z, a, k, sg))
                    steps.append(r)
            for r in steps:
                J = {z: q.jump(a, b) / q.level(a, b).std() for z, a, b, _ in r}; v = [J[z] for z in sorted(J)]; up_.append(all(x < y for x, y in zip(v, v[1:])))
                n[r[0][3]] += 1; high = max(high, J.get(2.75, 0)); low = min(low, J.get(3.25, 9))
            big = 9
            if p == 0:   # read, not a control: the law before this one, 2.97 dB of drive at Clip 1 (deck C 407, D 4500)
                o = Pair(p, amp); o.S = q.S; o.info = q.info; o.end = [q.end[0], q.sub(q.end[1], C=407.0, D=4500.0)]; m = [(a, b) for w in PLAN for _, a, b, _ in o.path(*w)]; o.steady([z for a, b in m for z in (a, b)]); big = max(o.jump(a, b) / o.level(a, b).std() for a, b in m)
            clean = []; half = []; own = []; tick = {1: [], -1: []}; nt = max(1, int(round(5e-5 / DT)))
            for d, g, up in PLAN:
                pa = q.path(d, g, up); y = Y[(d, g, up, ph[0])]; r0 = judge(q, d, g, up, Y, ph); w = np.arange(len(y)); s = q.S[pa[0][1]][(w + ph[0]) % NP].copy()
                for t, _, b, _ in pa: k = int(round(t / DT)); s[k:] = q.S[b][(w[k:] + ph[0]) % NP]
                read = lambda y, k: judge(q, d, g, up, {(d, g, up, ph[0]): y}, [ph[0]])[k][1]
                def put(y, k, t, x): i = int(round(t / DT)) + 2; z = y.copy(); z[i:i + len(c)] += (x * r0[k][2] * c)[:len(z) - i]; return z
                def smallest(k, t, sg):   # volts at the speaker of the smallest 0.05 ms click right at the contact that is caught (the first 0.1 ms counts only what lies outside the span old-new)
                    i = int(round(t / DT)) + 2; lo, hi = 0.0, 100.0
                    for _ in range(12):
                        x = (lo + hi) / 2; z = s.copy(); z[i:i + nt] += sg * x; lo, hi = (lo, x) if read(z, k) > 1 else (x, hi)
                    return hi
                for k, (t, _, _, _) in enumerate(pa):
                    if d in (None, "E"): [tick[sg].append(smallest(k, t, sg)) for sg in (1, -1)]
                    for dl in (0.0, 0.002):
                        clean += [read(put(s, k, t + dl, x), k) for x in (1.1, -1.1)]; half += [read(put(s, k, t + dl, x), k) for x in (0.5, -0.5)]; own.append(max(read(put(y, k, t + dl, x), k) for x in (1.1, -1.1)))
            ko = not all(up_) or low <= 1 or high >= 1 or min(clean) <= 1 or max(half) >= 1 or min(own) <= 1 or min(n.values()) == 0 or max(tick[1] + tick[-1]) >= 99; bad += ko
            print(f"{'FAIL' if ko else 'ok  '} control, Clip {p}-{p + 1}, {how}: changes of level from both ends and from the loudest and the quietest sound a late turn passes, {n[-1]} down and {n[1]} up, rise with their size in {sum(up_)} of {len(up_)}; 2.75 dB reads {high:.2f} at most, 3.25 dB {low:.2f} at least; planted clicks on a clean switch: "
                  f"of 1.1, {sum(x > 1 for x in clean)} of {len(clean)} caught, the lowest reads {min(clean):.2f}, of 0.5 the highest {max(half):.2f}; of 1.1 on the simulated turns, {sum(x > 1 for x in own)} of {len(own)} caught, the lowest {min(own):.2f}; the smallest 0.05 ms click right at a contact that is caught: up {min(tick[1]):.2f} to {max(tick[1]):.2f} V, down {min(tick[-1]):.2f} to {max(tick[-1]):.2f} V, on a sound of {max(np.ptp(q.S[z]) / 2 for z in q.end):.1f} V peak; (not a control) a 3.25 dB step of deck D moves the speaker by {min(ds)[0]:.2f} to {max(ds)[0]:.2f} dB and reads {min(x[1] for x in ds):.2f} to {max(x[1] for x in ds):.2f}{f"; (not a control) the law before, 2.97 dB, reads {big:.3f}" if p == 0 else ""}", flush=True)
    print(f"clip_turn control: {'FAIL' if bad else 'PASS'}   netlist {N.src_hash()}"); return bad
def FILM(kind, c):
    """a film capacitor's insulation resistance at its bound (DESIGN.md, "Film capacitors' leakage"): the sheet's minimum at 25 C, half of it after endurance, and the dielectric's factor to 85 C (PET 1/25, PP 1/20)"""
    u = c * 1e6; r = (15e9 if u <= 0.33 else 5e9 / u if u <= 1 else 1e9 / u) / 25 if kind == "PET" else (100e9 if u <= 0.33 else 30e9 / u) / 20; return 0.5 * r
KIND = {r: w[3] for w in (l.rstrip("\n").split(";") for l in open(os.path.join(os.path.dirname(HERE), "parts.csv"))) if len(w) > 3 and w[1] == "part" for r in w[0].split()}
POLAR = ("CT3", "CT4", "CS1B", "CQ2K"); UKL = {"CM8D": 100.0, "CSM": 100.0}   # the protection's two, by their type in README.md's parts list
def caps(deck):
    """({capacitor: (what, ohms, its two nodes)}, {left out: why}) of a deck's top level: every one goes through cap_leak"""
    o, out, sub = {}, {}, False
    for l in deck.splitlines():
        w = l.split(); sub = (sub or l.lower().startswith(".subckt")) and not l.lower().startswith(".ends")
        if sub or l[:1].upper() != "C" or len(w) < 4: continue
        k, r = cap_leak(w[0], farads(w[3]))
        if r: o[w[0]] = (k, r, w[1], w[2])
        else: out[w[0]] = k
    return o, out
def told(c, out):
    """one line: every capacitor of a deck by its class, and what is left out and why"""
    g = lambda d: "; ".join(f"{k}: {' '.join(n for n, x in d.items() if x == k)}" for k in dict.fromkeys(d.values())); return "capacitors leaking, " + g({n: x[0] for n, x in c.items()}) + (". Left out, " + g(out) if out else "")
def farads(x): u = {"p": 1e-12, "n": 1e-9, "u": 1e-6}; return float(x[:-1]) * u[x[-1]] if x[-1] in u else float(x)
def cap_leak(ref, c):
    """(what, ohms at 70 C and the end of life) of one of the circuit's capacitors, or (why it is left out, None). Every capacitor in a deck goes through here, so none can be missing from a list"""
    if ref not in KIND: return "not a part: a model's own or the wiring's", None
    if ref in UKL: return "electrolytic, UKL", leak.cap_leak_r("UKL", c, UKL[ref], "sheet70")
    if ref == "CPG": return "electrolytic, UKL, one of its two, as CPD0", leak.cap_leak_r("UKL", 100e-6, 50.0, "sheet70")
    if ref == "CPD0": return "electrolytic, UKL, one of its two (the other lies the wrong way round and may leak freely)", leak.cap_leak_r("UKL", 100e-6, 50.0, "sheet70")
    if c < 1e-9 or "c0g" in KIND[ref].lower(): return "C0G", None
    if c >= 0.99e-5: return "electrolytic", leak.cap_leak_r("polar" if ref in POLAR else "UES", c, 16.0 if ref in POLAR else 25.0, "sheet70")   # 0.01 / 0.03 CV, 3.5 times that at 70 C
    return ("PP", FILM("PP", c)) if "polyprop" in KIND[ref].lower() else ("PET", FILM("PET", c))   # polyester where parts.csv doesn't say: the leakiest film
PADIN = float(os.environ.get("CT_PADIN", 0.34e-3))   # what stands at the pad's input: the follower's offset and what the capacitor ahead of Gain lets through (0.22 and 0.12 mV)
def quiet(P_, fixed=False):
    """nothing playing, 70 C, every op-amp's offset and bias current, every capacitor's leakage. A diode or LED with next to nothing across it passes next to nothing: its leakage follows the voltage the simulation gives it, both ways, kT/q at the corner's temperature, the sheet's whole current from about 0.1 V; the voltage on each is printed.
    A junction with volts across it (the J201's gate) keeps the whole current. fixed: the strings' leakage as fixed currents, as it was until 2026-12-26: more than a dark LED can pass at 0.4 mV, so for information only"""
    told = {}; H = {rv: tail(reverb=rv) for rv in (0, 10)}; bp = butter(1, [20, 20e3], "bp", fs=SR, output="sos"); bad = 0; top = (0, "")
    L = lambda m: leak.leak_amps(m, "sheet70")
    for p in P_:
        lim = {rv: max(8.67e-3, min(hiss(reverb=rv, clip=c) for c in (p, p + 1))) for rv in H}
        for sg, way in (((1, "both"), (1, "up"), (-1, "down")) if fixed else ((1, ""), (-1, ""))):
            ev = rest(p); ts = []; x = 0.6
            for d, g in [(None, 0.0)] + [(d, g) for d in EL for g in LAGS]:
                for up in (1, 0): turn(ev, p if up else p + 1, p + 1 if up else p, x, d, g); ts.append((d, g, up, x)); x += GAP
            o = []
            for l in stage():
                w = l.split()
                if w[0].startswith("DS1") and not fixed: o.append(f"BLK{w[0]} {w[2]} {w[1]} I = {L(w[3]):g} * sgn(v({w[2]},{w[1]})) * (1 - exp(-abs(v({w[2]},{w[1]})) / {8.617e-5 * (273.15 + 70):.5f}))")
                elif w[0].startswith("DS1") and (way == "both" or ("U" in w[0][3:]) == (way == "up")): o.append(f"ILK{w[0]} {w[2]} {w[1]} {L(w[3]):g}")   # cathode to anode
                if w[0].startswith("XS1"): i = leak.input_amps(w[6], "sheet70"); o += [f"VO{w[0]} {w[0]}p {w[1]} {sg * 3e-3}", f"IBP{w[0]} 0 {w[1]} {sg * i}", f"IBN{w[0]} 0 {w[2]} {sg * i}"]; w[1] = w[0] + "p"; l = " ".join(w)
                if w[0][0] == "C":
                    k, r = cap_leak(w[0], farads(w[3])); told[w[0]] = f"{w[0]} {k}" + (f" {r / 1e6:.3g} Mohm" if r else " (left out)")
                    if r: o.append(f"RLK{w[0]} {w[1]} {w[2]} {r:.6g}")
                o.append(l)
            leds = [l.split()[:3] for l in stage() if l.startswith("DS1")]; nd = list(dict.fromkeys(n for z in leds for n in z[1:] if n != "0"))
            o = moving(o, ev, 1e-5, True) + [f"ILKJA d3a gja {L('MMBFJ201'):g}", f"VTIN gaw 0 {sg * PADIN}"]; _, v = solve(o, x, 1 / SR, ("cw", *nd), QUIET, 70.0); out = []
            for rv, h in H.items():
                y = sosfiltfilt(bp, through(v[:, 0], h)); out += [(np.abs(y[int((x - 0.002) * SR):int((x + GAP - 0.006) * SR)]).max(), rv, d, g, up) for d, g, up, x in ts]
            z0 = int(0.59 * SR); at = lambda n: 0.0 if n == "0" else 1e3 * float(v[z0, 1 + nd.index(n)]); rest_ = "; ".join(f"{e[3:]} {at(k) - at(a_):+.3f}" for e, a_, k in leds)
            w = max(out, key=lambda q: q[0] / lim[q[1]]); ko = not fixed and w[0] > lim[w[1]]; bad += ko; s = f"Clip {p}-{p + 1}, offsets {'up' if sg > 0 else 'down'}{', strings leaking a fixed current, ' + way if fixed else ''}: {1e3 * w[0]:.2f} mV at the speaker ({'all together' if w[2] is None else f'deck {w[2]} {1e3 * w[3]:.0f} ms late'}, {'up' if w[4] else 'down'}, Reverb {w[1]}), limit {1e3 * lim[w[1]]:.1f}"
            print(f"{'info' if fixed else 'FAIL' if ko else 'ok  '} {s}; cw stands at {1e3 * v[int(0.59 * SR), 0]:+.1f} mV, moves {1e3 * np.ptp(v[int(0.55 * SR):, 0]):.2f}\n       at rest across each diode, cathode over anode, mV: {rest_}", flush=True); top = max(top, (w[0] / lim[w[1]], s))
    print("  capacitors' leakage: " + "; ".join(told.values()))
    print(f"clip_turn quiet: {'information, no verdict' if fixed else 'FAIL' if bad else 'PASS'}: {bad} of {(3 if fixed else 2) * len(P_)} over; closest: {top[1]}   netlist {N.src_hash()}"); return bad
def guard():
    import dc_detect as DD
    ev = rest(0); x = 1.5
    for late in (None, "C", "D", "B"):
        for seq in (range(0, D.CLIP_TOP), range(D.CLIP_TOP, 0, -1)):
            for p in seq: turn(ev, p, p + seq.step, x, late, 0.010); x += 0.05
            x += 0.15
    T = x + 0.3; ev["E"] = [(0.0, (CF[5],))]; t, v = solve(moving(stage(), ev) + [chord(3.0)], T, 1 / (4 * SR), ("cw",), SETS); po = np.clip(through(resample_poly(v[:, 0], 1, 4), tail()), -26, 26); q = int(1.4 * SR); n = int(0.5 * SR); k = int(round(44 * P * SR)); bad = 0
    print(f"output {np.sqrt(np.mean(po[q:] ** 2)):.1f} V rms, at the rails {100 * np.mean(np.abs(po[q:]) > 25.9):.0f} % of the time", flush=True); still = np.r_[po[:q], np.tile(po[n:n + k], int(np.ceil((len(po) - q) / k)))][:len(po)]
    for nm, w in (("turning", po), ("no turning", still)):
        w = w * np.minimum(np.arange(len(w)) / 200, 1); f = tempfile.mktemp(suffix=".txt"); tt = 1.0 + np.arange(len(w) + 3) / SR; np.savetxt(f, np.r_[[[0.0, w[0]]], np.c_[tt, np.r_[w, [w[-1]] * 3]]], fmt="%.12g")
        for mains, bf in (("nominal", None), ("-10 %", 180), ("+10 %", None)):
            for fine in (1, 2, 3, 5):   # (a step at which the solver gets through)
              s = N.Deck(DD.net(DD.VPR[mains], None, bf, 1.0 + len(w) / SR, step=1 / SR, tmax=1 / SR / fine)).replace("@SRC@", f"AAO %v([ao]) aosrc\n.model aosrc filesource (file=\"{f}\" amploffset=[0] amplscale=[1] timeoffset=0 timescale=1 timerelative=false amplstep=false)\n")
              try: d, _ = run(s, "cguard"); break
              except Exception as e:
                if fine == 5 or "imestep" not in str(e): raise
            a, (vgs, pdf) = wr(d + "/o.txt", 2); m = a >= 1.3; ko = vgs[m].min() < DD.P["vgs_on"]; bad += ko; print(f"{'FAIL' if ko else 'ok  '} {nm}, mains {mains}: the detector {pdf[m].min():+.3f} to {pdf[m].max():+.3f} V; the switch's gate {vgs[m].min():.2f} V at least", flush=True)
        os.remove(f)
    print(f"clip_turn guard: {'FAIL' if bad else 'PASS'}   netlist {N.src_hash()}"); return bad
def note(ts): return "BTNT nt 0 V = 0.02*(" + " + ".join(f"(time>{t:.6g} ? (time<{t + 0.4:.6g} ? min((time-{t:.6g})/5m,1)*(sin(2*pi*110*(time-{t:.6g}))+.6*sin(2*pi*220*(time-{t:.6g})+1)+.4*sin(2*pi*330*(time-{t:.6g})+2)+.3*sin(2*pi*660*(time-{t:.6g})+.5)) : 0) : 0)" for t in ts) + ")/1.6"
HIGH, LOW = 8.0, -14.9   # V at the pad: the highest and lowest the amp itself gives. Four recordings' loudest second to 6 dB over full scale, every knob ahead of Gain at its ends, Gain 10: -14.21 to +7.60; with 39 resistors 1 % to their ends and the rails at 15.75 and 22.55 V -14.93 to +7.97
def settle(P_, burst=("amp", 5.0, 13.5)):
    """a soft note after a loud burst, less the burst alone, against the note alone, at the speaker's terminals (the linear part of the amp behind the stage), 41 Hz to 20 kHz. The family's rule (2026-12-26): its level within 1 dB from 50 ms after the burst and 0.5 dB from 200 ms, 20 ms windows; what stands at 20 ms, the thirds and the burst's own tail are information.
    "amp": lopsided as the amp's own, no DC in it, up to the highest voltage it reaches there. 13.5 V both ways is more than it can give: information"""
    WAIT = (0.020, 0.050, 0.100, 0.200, 1.000); H = tail(master=5); bp = butter(2, [41, 20e3], "bp", fs=SR, output="sos"); bad = 0; top = (0, ""); rest_ = (-999, ""); BU = [0.3 + 1.5 * k for k in range(5)]; ON = [b + 0.5 + w for b, w in zip(BU, WAIT)]; T = ON[-1] + 0.45
    F = 1000 * 2 ** (np.arange(-14, 14) / 3); W = np.ones(int(0.4 * SR)); e = int(0.05 * SR); W[:e] = np.sin(np.linspace(0, np.pi / 2, e)) ** 2; W[-e:] = W[:e][::-1]; f = np.fft.rfftfreq(len(W), 1 / SR); q = 960; n = len(W) // q
    third = lambda y: np.array([np.sum(np.abs(np.fft.rfft(y * W))[(f >= c * 2 ** (-1 / 6)) & (f < c * 2 ** (1 / 6))] ** 2) for c in F]); r = lambda z: np.sqrt(np.mean(z[:n * q].reshape(n, q) ** 2, 1))
    for p in P_:
        def play(a, soft):
            own_ = a == "amp"; w = (lambda x: f"max({LOW / HIGH:.6g}, {10.5 / 7.6:.6g}*(sin({x}-0.2546)+{3 / 10.5:.6g}*cos(2*({x}-0.2546))))") if own_ else (lambda x: f"sin({x})")
            b = " + ".join(f"(time>{b:.6g} ? (time<{b + 0.5:.6g} ? {w(f'2*pi*110*(time-{b:.6g})')} : 0) : 0)" for b in BU)
            t, v = solve(moving(stage(), rest(p)) + ([note(ON)] if soft else []) + [f"BTIN gaw 0 V = {'v(nt)' if soft else '0'} + {HIGH if own_ else a:g}*({b})"], T, 1 / SR, PROBE, SETS); return sosfiltfilt(bp, through(v[:, 0], H)), np.abs(v[:, 1:]).max()
        ref = play(0.0, True)[0]; no = 0
        for a in burst:
            y, op = play(a, True); z, _ = play(a, False); o = []; info = a == 13.5; nm = f"Clip {p}, " + (f"the amp's own most ({LOW:g} / +{HIGH:g} V)" if a == "amp" else f"{a:g} V")
            for w_, x in zip(WAIT, ON):
                k = int(round(x * SR)); A, B, C = (g[k:k + len(W)] for g in (y - z, ref, z)); d = db(r(A) / r(B)); d3 = 10 * np.log10(third(A) / third(B)); d3 = d3[third(B) > third(B).max() * 1e-3]; late = w_ + np.arange(n) * q / SR >= 0.0499; c = db(r(C)[late] / np.median(r(B))).max()
                tw = w_ + np.arange(n) * q / SR; oc = d3[np.argmax(np.abs(d3))]; lim = np.where(tw < 0.0499, np.inf, np.where(tw < 0.1999, 1.0, 0.5)); iu = int(np.argmax(np.abs(d) / lim)); u = float(abs(d[iu]) / lim[iu]); ko = u > 1 and not info; no += ko; x5 = d[tw >= 0.1999]; x5 = x5[np.argmax(np.abs(x5))]; o.append(f"{1e3 * w_:.0f} ms {'FAIL ' if ko else ''}from 200 ms {x5:+.2f}, first {d[0]:+.2f} ({oc:+.2f}, {c:.0f})"); lv = d[iu]; at = f"{nm}, {1e3 * tw[iu]:.0f} ms after"
                top = top if info else max(top, (u, f"{at}: {lv:+.2f} dB of {lim[iu]:g}")); rest_ = max(rest_, (c, at))
            no += op > OPMAX and not info; print(f"  {nm}{' (information)' if info else ''}: " + ";  ".join(o) + f" dB (the note begins so long after the burst: its largest error from 200 ms after the burst on, its first 20 ms; information: worst third, the burst's own tail re the note); op-amps to {op:.1f} V", flush=True)
        bad += no > 0
    print(f"clip_turn settle{' with the old gate' if OLDGATE else ''}: {'FAIL' if bad else 'PASS'}, {bad} of {len(P_)} positions over; closest: {top[1]}; largest tail {rest_[0]:.1f} dB re the note ({rest_[1]})   netlist {N.src_hash()}"); return bad
def report():
    bad = 0
    for p in range(D.CLIP_TOP):
        f = os.path.join(OUT, f"{p}.json"); j = json.load(open(f)) if os.path.exists(f) else {}
        if j.get("src") != N.src_hash() or j.get("yard") != YARD: print(f"  none Clip {p}-{p + 1}: no result for this circuit"); bad += 1; continue
        bad += j["bad"] > 0
        for a, how in AMPS: r = [x for x in j["rows"] if x["amp"] == a and "deck" in x]; w, l = (max(r, key=lambda x: x[k]) for k in ("jump", "left")); print(f"  {'FAIL' if max(w['jump'], l['left']) > DRAWN else 'ok  '} Clip {p}-{p + 1}, {how}: jump {w['jump']:.2f} ({'all together' if w['deck'] is None else f"deck {w['deck']} {1e3 * w['lag']:.0f} ms late"}, {'up' if w['up'] else 'down'}; per deck, as before, {max(x['jump_deck'] for x in r):.2f}), left over {l['left']:.2f}, {j['moments']} moments")
    print(f"clip_turn chord: {'FAIL' if bad else 'PASS'}, {bad} of {D.CLIP_TOP} pairs failed or missing   netlist {N.src_hash()}"); return bad
if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("what", choices=("chord", "control", "quiet", "guard", "settle", "ends", "whole", "screen", "gone", "planted", "wave", "report", "meanrule")); ap.add_argument("pairs", nargs="*", type=int); ap.add_argument("--moments", type=int, choices=(2, 4), default=4); ap.add_argument("--oldgate", action="store_true"); ap.add_argument("--ends", action="store_true"); ap.add_argument("--info", action="store_true"); ap.add_argument("--fixed", action="store_true"); ap.add_argument("--early", action="store_true"); ap.add_argument("--check", action="store_true"); ap.add_argument("--bothlate", action="store_true"); ap.add_argument("--deck", default="all", choices=("A", "B", "C", "D", "E", "all")); a = ap.parse_args(); OLDGATE = a.oldgate; DOUBLE = () if a.bothlate else DOUBLE; assert not a.bothlate or (a.what in ("whole", "screen", "quiet") and a.deck in "BCall"), "--bothlate: whole, screen or quiet, deck B or C"; a.bothlate and print("--bothlate: BOTH contacts of the late pair move together (the deck named, or B and C each on one contact)"); os.makedirs(OUT, exist_ok=True); ps = a.pairs or list(range(D.CLIP_TOP))
    if a.what == "chord":
        for p in ps:
            f = os.path.join(OUT, f"{p}.json"); j = json.load(open(f)) if os.path.exists(f) else {}
            if j.get("src") == N.src_hash() and j.get("yard") == YARD and j["moments"] >= a.moments: print(f"Clip {p}-{p + 1}: kept"); continue
            r = pair(p, a.moments); json.dump(r, open(f + ".new", "w")); os.replace(f + ".new", f)
        sys.exit(1 if report() else 0)
    sys.exit(1 if dict(quiet=lambda: quiet(ps, a.fixed), screen=lambda: screen(ps, a.info, None if a.deck == 'all' else a.deck), wave=wave, planted=planted, meanrule=meanrule, gone=lambda: gone(ps, (None,) if a.deck == 'all' else (None, a.deck)), control=lambda: control(a.pairs or [0, 8]), guard=guard, ends=ends, whole=lambda: sum(whole(p, None if a.deck == 'all' else a.deck, -LAGS[0] if a.early else LAGS[0], a.ends, a.check) for p in a.pairs), settle=lambda: settle(a.pairs or list(range(D.CLIP_TOP + 1)), ("amp", 13.5)) if OLDGATE else settle(a.pairs or list(range(D.CLIP_TOP + 1))), report=report)[a.what]() else 0)
