#!/usr/bin/env python3
"""Render docs/samples from docs/samples/permutations.txt: the puzzle-remains lead DI (docs/play/recordings, or pass a WAV path)
through rickhouse_cli, then -18 LUFS (measured on the 2-channel file) with a transparent lookahead peak limiter (-1.5 dBFS ceiling,
no other compression, so the amp's own dynamics are what you hear), and Opus (128 kbps VBR) encoded straight from the float WAV.
Needs numpy, scipy, soundfile, pyloudnorm and ffmpeg with libopus.

permutations.txt lines are  name|key=value ...  with an optional third field  |group=NAME. Samples in a group share one gain, the
one that puts the group's first sample at -18 LUFS, so a knob that changes level (Sag) is heard doing it. Each grouped sample's
intended offset from -18 is written to docs/samples/levels.json, which tools/check_samples.py reads.

Every name starts with what the setting measurably is, and the script refuses to run if a name disagrees. It plays the first 30 s
of the guitar part the samples use (docs/play/recordings, in the repo) through the setting with reverb off, and measures the
A-weighted share of the output, 60 Hz to 12 kHz, that no slowly moving gain or EQ on the part explains: distortion as it is played,
chords and hard picks included. Under 15% is Clean, 15-32% Edge of breakup, 32-56% Crunch, over 56% Heavy crunch.
`render_samples.py --check-labels` runs only that check (needs ffmpeg).

Usage: render_samples.py [DI.wav] [--only 01,02,...]  (--only: just those sample numbers; a grouped sample also renders the rest of
its group so they share the gain)"""
import numpy as np, soundfile as sf, subprocess, os, sys, tempfile, json
from concurrent.futures import ThreadPoolExecutor
from scipy.ndimage import minimum_filter1d

R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
T = tempfile.mkdtemp()
args = sys.argv[1:]
ONLY = None
if "--only" in args:
    i = args.index("--only"); ONLY = set(args[i + 1].split(",")); del args[i:i + 2]
CLI = next((p for p in (os.environ.get("RICKHOUSE_CLI", ""), f"{R}/tools/rickhouse_cli", f"{R}/build/rickhouse_cli") if p and os.path.exists(p)), f"{R}/build/rickhouse_cli")
SR = 48000
JOBS = int(os.environ.get("JOBS", 6))
EFFECTS_OFF = ["reverb=0"]
PART = f"{R}/docs/play/recordings/the-puzzle-remains-lead.opus"
_part = []

def part():
    if not _part:
        subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", PART, "-t", "30", "-ac", "1", "-ar", str(SR), "-f", "f32le", f"{T}/part.f32"], check=True)
        _part.append(np.fromfile(f"{T}/part.f32", np.float32).astype(float))
    return _part[0]

def played_distortion(knobs):
    """percent (amplitude) of the output that a linear fit per frequency band, moving over about half a second, can't explain"""
    from scipy.signal import stft
    from scipy.ndimage import uniform_filter1d
    x = part(); fd, o = tempfile.mkstemp(suffix=".f32", dir=T); os.close(fd)
    subprocess.run([CLI, f"{T}/part.f32", o, str(SR)] + knobs.split() + EFFECTS_OFF, check=True, stderr=subprocess.DEVNULL)
    y = np.fromfile(o, np.float32).astype(float); n = min(len(x), len(y))
    os.unlink(o)
    f, _, X = stft(x[:n], SR, nperseg=4096); Y = stft(y[:n], SR, nperseg=4096)[2]
    m = lambda q: uniform_filter1d(q, 25, axis=1, mode="constant")   # +/-12 frames of 43 ms
    c = Y * np.conj(X); Syy = m(np.abs(Y) ** 2); lin = (m(c.real) ** 2 + m(c.imag) ** 2) / (m(np.abs(X) ** 2) + 1e-13)
    g = np.maximum(f, 1.0); w = (12194 ** 2 * g ** 4 / ((g ** 2 + 20.6 ** 2) * np.sqrt((g ** 2 + 107.7 ** 2) * (g ** 2 + 737.9 ** 2)) * (g ** 2 + 12194 ** 2))) ** 2
    b = (f > 60) & (f < 12000); return 100 * np.sqrt(((Syy - lin) * w[:, None])[b].sum() / (Syy * w[:, None])[b].sum())

def character(knobs):
    d = played_distortion(knobs)
    return ("clean" if d < 15 else "edge of breakup" if d < 32 else "crunch" if d < 56 else "heavy crunch"), d

def check_labels():
    bad = 0; rows = [l.rstrip("\n").split("|")[:2] for l in open(f"{R}/docs/samples/permutations.txt") if l.strip()]; part()
    with ThreadPoolExecutor(JOBS) as pool: measured = list(pool.map(lambda r: character(r[1]), rows))
    for (name, knobs), (c, d) in zip(rows, measured):
        head = name[3:].split(" - ")[0].lower()
        ok = head.startswith(c) and not (c == "crunch" and head.startswith("heavy crunch"))
        bad += not ok; print(f"{'PASS' if ok else 'FAIL'}  {name[:68]}: measures {c} ({d:.1f}% on the guitar part)", flush=True)
    return bad

if "--check-labels" in args:
    sys.exit(check_labels())
if check_labels():
    sys.exit("a sample's name disagrees with what it measures; rename it first")

import pyloudnorm as pl
DI_SRC = args[0] if args else PART
di_f32 = f"{T}/di.f32"
subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", DI_SRC, "-ac", "1", "-ar", str(SR), "-f", "f32le", di_f32], check=True)
# append 3 s of silence so spring reverb tails finish naturally before trimming
di_arr = np.concatenate([np.fromfile(di_f32, np.float32), np.zeros(3 * SR, np.float32)])
di_arr.tofile(di_f32)

def limit(y, sr, ceil_db=-1.5, look=0.003, rel=0.05):   # lookahead peak limiter: gain = min over the window of ceiling/|x|, smoothed
    ceil = 10 ** (ceil_db / 20); a = np.abs(y).max(1); need = np.minimum(1, ceil / np.maximum(a, 1e-12))
    g = minimum_filter1d(need, size=2 * int(look * sr) + 1); k = np.exp(-1 / (rel * sr)); s = 1.0; out = np.empty_like(g)
    for i in range(len(g)):
        s = g[i] if g[i] < s else k * s + (1 - k) * g[i]; out[i] = s
    return y * out[:, None]

os.makedirs(f"{R}/docs/samples", exist_ok=True)
lines = [l.rstrip("\n").split("|") for l in open(f"{R}/docs/samples/permutations.txt") if l.strip()]
groups = {}
for f in lines:
    if len(f) > 2 and f[2].startswith("group="): groups.setdefault(f[2][6:], []).append(f[0])
want = {f[0] for f in lines if not ONLY or f[0].split()[0] in ONLY}
for g, members in groups.items():
    if want & set(members): want |= set(members)
lp = f"{R}/docs/samples/levels.json"; levels = json.load(open(lp)) if os.path.exists(lp) else {}

def render_raw(f):
    name, knobs = f[0], f[1]
    key = name.split()[0]
    raw_path = f"{T}/r_{key}.f32"
    subprocess.run([CLI, di_f32, raw_path, str(SR)] + knobs.split(), check=True, stderr=subprocess.DEVNULL)
    m = np.fromfile(raw_path, np.float32).astype(float)
    os.unlink(raw_path)
    y = np.column_stack([m, m])
    env = np.abs(y).max(1); last = np.where(env > 10 ** (-50 / 20) * env.max())[0][-1]   # keep reverb tail down to -50 dB
    y = y[:min(len(y), last + int(0.3 * SR))]
    L = pl.Meter(SR).integrated_loudness(y)
    return name, key, f[2][6:] if len(f) > 2 and f[2].startswith("group=") else None, y, L

def finish_encode(item):
    name, key, grp, y, g = item
    y = limit(y * 10 ** (g / 20), SR)
    Lf = pl.Meter(SR).integrated_loudness(y)
    wav_path = f"{T}/u_{key}.wav"
    sf.write(wav_path, y.astype(np.float32), SR, subtype="FLOAT")
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", wav_path, "-c:a", "libopus", "-b:a", "128k", "-vbr", "on",
                    "-compression_level", "10", "-application", "audio", f"{R}/docs/samples/{name}.opus"], check=True)
    os.unlink(wav_path)
    print(f"{name}: {Lf:.1f} LUFS" + (f" (group {grp})" if grp else ""), flush=True)
    return key, grp, Lf

todo = [f for f in lines if f[0] in want]
with ThreadPoolExecutor(JOBS) as pool:
    rendered = list(pool.map(render_raw, todo))

gain = {}
to_encode = []
for name, key, grp, y, L in rendered:
    g = -18 - L if grp is None else gain.setdefault(grp, -18 - L)
    to_encode.append((name, key, grp, y, g))

with ThreadPoolExecutor(JOBS) as pool:
    for key, grp, Lf in pool.map(finish_encode, to_encode):
        if grp is None: levels.pop(key, None)
        else: levels[key] = round(Lf + 18, 1)

json.dump(dict(sorted(levels.items())), open(lp, "w"), indent=1)
