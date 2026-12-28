"""Checks on a rendered sample folder (SPDX-License-Identifier: AGPL-3.0-or-later): every WAV at -18 LUFS (+-0.1), peak at or
under -1.5 dBFS, finite, no DC; the raw speaker renders' loudness for the level pairs (Shade 0/7, Clip 0/10, input -6/0/+6 dB),
and the Opus files decodable.     check_renders.py DIR"""
import sys, os, glob, subprocess, numpy as np, soundfile as sf, paths
sys.path.insert(0, paths.suite_dir()); import perceptual as PM
import cab
d = sys.argv[1]; bad = 0
for w in sorted(glob.glob(os.path.join(d, "*.wav"))):
    y, sr = sf.read(w); L = PM.lufs(y); pk = 20 * np.log10(np.abs(y).max()); dc = float(np.mean(y))
    ok = np.isfinite(y).all() and abs(L + 18) <= 0.1 and pk <= -1.5 + 1e-3 and abs(dc) < 1e-3
    o = w[:-4] + ".opus"; dec = subprocess.run(["opusdec", "--quiet", o, "/dev/null"], capture_output=True).returncode == 0 if os.path.exists(o) else False
    bad += (not ok) or (not dec)
    print(f"{'OK ' if ok and dec else 'BAD'} {os.path.basename(w)[:70]:70s} {L:6.2f} LUFS peak {pk:6.2f} dBFS dc {dc:+.1e} opus {'ok' if dec else 'MISSING/BAD'}")
raw = {os.path.basename(p)[:2]: np.load(p) for p in glob.glob(os.path.join(d, "*_line_raw.npy"))}
def lu(k): return PM.lufs(cab.mic(raw[k].astype(float))) if k in raw else float("nan")
for a, b, what in (("04", "05", "Shade 0 -> 7"), ("06", "07", "Clip 0 -> 10"), ("10", "04", "input -6 -> 0 dB"), ("04", "11", "input 0 -> +6 dB")):
    print(f"{what}: Mic loudness before matching {lu(a):.2f} -> {lu(b):.2f} LUFS ({lu(b) - lu(a):+.2f} LU)")
sys.exit(1 if bad else 0)
