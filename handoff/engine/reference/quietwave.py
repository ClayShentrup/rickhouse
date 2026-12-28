#!/usr/bin/env python3
"""quietwave.py: the test sound for reading 2's quiet group (COMMON.md, THE QUIET GROUP'S TEST SOUND, 2026-12-26). Not for a public repo.

One of the four recordings with a pattern on the INPUT, once a second: 0 to .4 s as recorded, .4 to .5 s falling evenly in dB, .5 to 1.0 s down by the depth; the two depths take turns by the second. Getting loud again takes the first 10 ms of
the next second (even in dB too), so that no step stands anywhere; the copy's first and last 5 ms are faded. Turns: .55 .65 .75 .85 s into each second, their window (.085 s: a late deck's 5 + 80 ms) wholly in the quiet part and .2 s before the
copy's end. They go up and down in turn, so in ONE run each place in the second always has the same direction: make the run again with first="down" for the other half. An amp that can turn both ways at every moment needs only one run.
Four recordings, 10 s each: 39 moments a recording, 156 per direction from both runs (or from one run turned both ways), 78 from one run.

    import quietwave as Q
    q = Q.make("rhythm", 0, 10, 22, 34, 48000)          # recording, start [s], length [s], the two depths [dB at the input], sample rate; first="up"
    q["wave"]        float64, full scale 1 = the recording's own; q["stamp"] settings and SHA-256
    q["moments"]     list of dicts: t [s], n (sample), way "up"/"down", depth [dB], place 0..3
    q["controls"]    the 3.0 dB control, four waves (one for each place in the second): dict(wave, moments = their numbers in q["moments"]).
                     Each second plays 3.0 dB softer up to the moment and plain from that sample to the second's end, where it is the same numbers as q["wave"]: so the reference is the turn's own (the plain run, Clip still).
    Q.levels(q, speaker, rate)                           # what the settled speaker does at each moment, dB under the loudest 80 ms: choose the depths by it (about 22-25 and 35); loudest= gives the plain recording's own loudest rms

    quietwave.py RECORDING START LENGTH DEPTH1 DEPTH2 RATE OUT [down]    writes OUT.f32, OUT_ctl0..3.f32 (32-bit floats) and OUT.json (moments, stamp)
    quietwave.py levels OUT.json SPEAKER.f32 RATE [LOUDEST]              prints the level at the speaker for each moment
    quietwave.py test                                                    "failed 0"
"""
import sys, os, json, math, hashlib, numpy as np, soundfile as sf
VERSION = 1; HERE = os.path.dirname(os.path.realpath(__file__)); WEB = os.path.join(HERE, "refs", "web-recordings")
FILES = dict(puzzle="the-puzzle-remains-lead", rhythm="shape-of-the-almost-rhythm", redrocks="red-rocks-riff", chorus="shape-of-the-almost-chorus-lead")
LOUD, FALL, FIRST, GRID, WINDOW, AFTER, RISE, EDGE, CONTROL = .4, .1, .05, .1, .085, .2, .01, .005, -3.0
def recording(name, start, length, rate):
    p = os.path.join(WEB, FILES[name] + ".wav"); fs = sf.info(p).samplerate; n = round(length * rate); pad = 0 if fs == rate else min(.05, start); a = round((start - pad) * fs); x = sf.read(p, start=a, frames=round((length + 2 * pad + .05) * fs) if fs != rate else round(length * fs), dtype="float64", always_2d=True)[0]
    assert x.shape[1] == 1 or np.array_equal(x[:, 0], x[:, 1]), "not mono"; x = x[:, 0]
    if fs != rate: from scipy.signal import resample_poly; g = math.gcd(int(fs), int(rate)); x = resample_poly(x, int(rate) // g, int(fs) // g)[round(pad * rate):]
    assert len(x) >= n, f"{name}: only {len(x) / rate:.2f} s from {start} s"; return x[:n], fs
def pattern(n, rate, depths, soft=None):
    """gain in dB, sample by sample; soft: place in the second of the control's moment (3.0 dB softer before it, plain from it on)"""
    i = np.arange(n); s = (i + 1e-9) // rate; s = s.astype(int); t = (i - s * rate) / rate; d = np.asarray(depths, float)[s % 2]; g = np.where(t < LOUD, 0., np.where(t < LOUD + FALL, -d * (t - LOUD) / FALL, -d))
    if soft is not None: m = np.array([round((k + LOUD + FALL + FIRST + GRID * soft) * rate) for k in range(int(s[-1]) + 1)])[s]; g = np.where(i < m, g + CONTROL, g)
    lift = 0. if soft is None else CONTROL; before = -np.asarray(depths, float)[(s - 1) % 2]; up = t < RISE; g[up] = (before + (lift - before) * t / RISE)[up]; return g
def make(name, start, length, depth1, depth2, rate=48000, first="up"):
    assert first in ("up", "down") and min(depth1, depth2) > 0 and int(rate) == rate; rate = int(rate); x, fs = recording(name, start, length, rate); n = len(x); e = round(EDGE * rate); edge = np.ones(n); edge[:e] = np.arange(e) / e; edge[-e:] = np.arange(e)[::-1] / e
    x = x * edge; wave = lambda soft=None: x * 10 ** (pattern(n, rate, (depth1, depth2), soft) / 20); M = []
    for s in range(math.ceil(length)):
        for p in range(20):
            t = LOUD + FALL + FIRST + GRID * p
            if t + WINDOW > 1 + 1e-9: break
            if s + t + AFTER <= length + 1e-9: M.append(dict(t=round(s + t, 6), n=round((s + t) * rate), way=("up", "down")[(len(M) + (first == "down")) % 2], depth=float((depth1, depth2)[s % 2]), place=p))
    w = wave(); ctl = [dict(wave=wave(p), moments=[k for k, m in enumerate(M) if m["place"] == p]) for p in sorted({m["place"] for m in M})]; h = hashlib.sha256(w.astype("<f8").tobytes() + b"".join(c["wave"].astype("<f8").tobytes() for c in ctl) + json.dumps(M).encode()).hexdigest()
    return dict(wave=w, moments=M, controls=ctl, rate=rate, stamp=dict(tool=f"quietwave.py {VERSION}", recording=name, start=start, length=length, depths_db=[depth1, depth2], rate=rate, file_rate=fs, first=first, moments=len(M), up=sum(m["way"] == "up" for m in M), control_db=CONTROL, sha256=h))
def levels(q, speaker, rate, loudest=None, say=print):
    """dB under the loudest 80 ms (of this run, or loudest= the plain recording's own, rms) of the settled speaker's 80 ms from each moment"""
    y = np.asarray(speaker, float); W = round(.08 * rate); c = np.r_[0, np.cumsum(y ** 2)]; r = lambda a: math.sqrt(max(c[a + W] - c[a], 0) / W); top = loudest or max(r(a) for a in range(0, len(y) - W, max(1, round(.002 * rate)))); out = []
    for k, m in enumerate(q["moments"]): v = r(round(m["t"] * rate)); out.append(20 * math.log10(max(v, 1e-12) / top)); say(f"{k:3d} {m['t']:6.2f} s {m['way']:4s} input -{m['depth']:g} dB, place {m['place']}: speaker {1e3 * v:9.2f} mV rms, {out[-1]:6.1f} dB")
    for d in q["stamp"]["depths_db"]: v = [o for o, m in zip(out, q["moments"]) if m["depth"] == d]; say(f"input -{d:g} dB: speaker {min(v):.1f} to {max(v):.1f} dB under the loudest ({1e3 * top:.0f} mV rms), median {np.median(v):.1f}; {sum(o < -20 for o in v)} of {len(v)} more than 20 dB under")
    return out
def test():
    import subprocess; bad = 0
    def ck(n, ok, d=""): nonlocal bad; bad += not ok; print("PASS" if ok else "FAIL", n, d, flush=True)
    R = 48000; q = make("rhythm", 0, 10, 25, 37, R); w = q["wave"]; x = recording("rhythm", 0, 10, R)[0]; n = lambda t: round(t * R)
    same = [subprocess.run([sys.executable, "-B", os.path.realpath(__file__), "stamp", "rhythm", "0", "10", "25", "37", "48000"], capture_output=True, text=True).stdout.strip() for _ in range(2)]; ck("same call, same waves, bit for bit (here and in two new processes)", same == [q["stamp"]["sha256"]] * 2, same[0][:12])
    ck("other settings, other stamp", make("rhythm", 0, 10, 25, 38, R)["stamp"]["sha256"] != q["stamp"]["sha256"]); ck("as recorded from 10 ms to .4 s", all(np.array_equal(w[n(s + .01):n(s + .4)], x[n(s + .01):n(s + .4)]) for s in range(10)))
    g = pattern(10 * R, R, (25, 37)); ck("the fall is even in dB, ends at .5 s, then stays", all(np.allclose(np.diff(g[n(s + .4):n(s + .5)]), -(25, 37)[s % 2] / (.1 * R), atol=1e-9) and np.all(g[n(s + .5):n(s + 1)] == -(25, 37)[s % 2]) for s in range(9))); ck("no step anywhere: the gain moves at most .1 dB a sample", np.abs(np.diff(g)).max() < .1, f"{np.abs(np.diff(g)).max():.4f}")
    t = np.arange(10 * R) / R; tone = np.sin(2 * np.pi * 110 * t) * 10 ** (g / 20); from_ = lambda v, a, b: 20 * math.log10((np.abs(np.convolve(v, hp, "same")) / 10 ** (g / 20))[n(a):n(b)].max()); k = np.arange(-480, 481); lp = 2 * 2000 / R * np.sinc(2 * 2000 / R * k) * np.blackman(961); hp = -lp; hp[480] += 1
    c = [from_(tone, s + .39, s + .54) for s in range(9)]; ck("the fall makes no click: a 110 Hz tone's part over 2 kHz stays 80 dB under the tone's own level at that instant (its two corners)", max(c) < -80, f"{max(c):.1f} dB"); y = tone.copy(); y[n(.45227):] *= 1.001; ck("... and a planted step of a thousandth in the gain, at the tone's crest, would show", from_(y, .39, .54) > -80, f"{from_(y, .39, .54):.1f} dB")
    M = q["moments"]; ck("windows inside the quiet part, .2 s before the end, on the 100 ms grid from 50 ms after the fall", all(m["t"] % 1 >= .55 - 1e-6 and m["t"] % 1 + WINDOW <= 1 and m["t"] + .2 <= 10 + 1e-9 and abs(((m["t"] - .05) * 10) % 1 - round(((m["t"] - .05) * 10) % 1)) < 1e-6 and m["n"] == n(m["t"]) for m in M) and len(M) == 39, len(M)); ck("up and down in turn; first=down gives the other half", all(a["way"] != b["way"] for a, b in zip(M, M[1:])) and all(a["way"] != b["way"] for a, b in zip(M, make("rhythm", 0, 10, 25, 37, R, "down")["moments"])))
    ck("both depths, both directions", {(m["depth"], m["way"]) for m in M} == {(d, v) for d in (25., 37.) for v in ("up", "down")}, {k: sum((m["depth"], m["way"]) == k for m in M) for k in {(m["depth"], m["way"]) for m in M}}); ok = sorted(i for c in q["controls"] for i in c["moments"]) == list(range(len(M))); soft = 10 ** (-3 / 20)
    for c in q["controls"]:
        for i in c["moments"]: m = M[i]; s = int(m["t"]); v = c["wave"]; ok &= np.array_equal(v[m["n"]:min(n(s + 1), len(v))], w[m["n"]:min(n(s + 1), len(w))]) and np.allclose(v[n(s + .01):m["n"]], soft * w[n(s + .01):m["n"]], rtol=1e-12, atol=0)
    ck("control: 3.0 dB softer up to its moment, from that sample on the same numbers; every moment has one", ok)
    for f in FILES: z = make(f, 2, 10, 20, 30, R); ck(f"{f}: read, not silent, never over the recording", 0 < np.abs(z["wave"]).max() <= np.abs(recording(f, 2, 10, R)[0]).max() + 1e-12, len(z["moments"]))
    h = make("rhythm", 0, 10, 25, 37, 2 * R); d = h["wave"][::2] - w; ck("96 kHz: the same sound (to -60 dB) and the same times", np.sqrt(np.mean(d ** 2)) < 1e-3 * np.sqrt(np.mean(w ** 2)) and [m["t"] for m in h["moments"]] == [m["t"] for m in M], f"{20 * math.log10(np.sqrt(np.mean(d ** 2) / np.mean(w ** 2))):.0f} dB")
    o = levels(dict(q, stamp=q["stamp"]), np.repeat(10 ** (g / 20), 1), R, say=lambda *_: None); ck("levels reads 25 and 37 dB on a steady sound", all(abs(v + m["depth"]) < 1e-6 for v, m in zip(o, M))); print("failed", bad); return bad
if __name__ == "__main__":
    a = sys.argv[1:]
    if not a or a[0] in ("-h", "--help"): print(__doc__)
    elif a[0] == "test": sys.exit(test())
    elif a[0] == "levels": q = json.load(open(a[1])); levels(q, np.fromfile(a[2], "<f4"), float(a[3]), float(a[4]) if len(a) > 4 else None)
    else:
        k = a[0] == "stamp"; a = a[k:]; q = make(a[0], float(a[1]), float(a[2]), float(a[3]), float(a[4]), int(a[5]), "down" if "down" in a[6:] else "up")
        if k: print(q["stamp"]["sha256"])
        else: [v.astype("<f4").tofile(a[6] + s + ".f32") for s, v in [("", q["wave"])] + [(f"_ctl{i}", c["wave"]) for i, c in enumerate(q["controls"])]]; json.dump(dict(stamp=q["stamp"], moments=q["moments"], controls=[c["moments"] for c in q["controls"]]), open(a[6] + ".json", "w"), indent=1); print(json.dumps(q["stamp"]))
