"""tools/di.py write_source: the wave band-limited to 8 times its rate before the simulator joins it by straight lines. feed_apply.py TREE"""
import sys, os
f = os.path.join(sys.argv[1], "tools/di.py"); s = open(f).read()
def r(a, b):
    global s
    if s.count(a) != 1: raise SystemExit(f"STOP {s.count(a)} times: {a[:80]!r}")
    s = s.replace(a, b)
r("def write_source(path, y, sr=48000, t0=0.0, hold=3):\n", "FEED = 8\ndef write_source(path, y, sr=48000, t0=0.0, hold=3):\n    # (2026-12-28) filesource joins its rows by straight lines. Between rows at 48 kHz that puts images of every note around 48 kHz into the amp (a tone at f stands (f / (48000 - f))^2 under itself there: -39 dB at 5 kHz, -90 at 275 Hz),\n    # and where a stage clips they fall back into the audible band. The lines also take the top off the note itself: .3 dB at 5 kHz, 1.3 at 10 kHz (sinc squared). The plug-in band-limits first; so does this now: FEED times the rate, then the lines. A wave that already comes at more than 96 kHz is written as it is.\n")
r("y = np.asarray(y, float); y = np.r_[y, np.full(hold, y[-1])]\n", "y = np.asarray(y, float); y = np.r_[y, np.full(hold, y[-1])]\n    if sr <= 96000: y = resample_poly(y, FEED, 1, padtype=\"edge\"); sr = sr * FEED\n")
if "resample_poly" not in s.split("def write_source")[0]: s = s.replace("\nFEED = 8\n", "\nfrom scipy.signal import resample_poly\nFEED = 8\n")
open(f, "w").write(s); print("WRITTEN")
