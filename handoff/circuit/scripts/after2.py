"""the soft note after a loud one as the engine agent reads it: half of (loud + note) less (loud - note), Hann of four cycles from 50 ms after the last sample, against the note alone (before the loud one). after2.py FILE.npz ..."""
import sys, numpy as np
SR = 48000; n = int(round(4 * SR / 220)); w = np.hanning(n)
def lv(y, i): t = np.arange(n) / SR; return 20 * np.log10(abs(2 * np.sum(y[i:i + n] * w * np.exp(-2j * np.pi * 220 * t)) / w.sum()))
for f in sys.argv[1:]:
    z = np.load(f); h = (z["a"] - z["b"]) / 2; r = [lv(h, i) for i in range(int(.2 * SR), int(.44 * SR), int(.02 * SR))]; e = SR
    print(f.split("/")[-1], f"note alone {np.mean(r):+.2f} dBV (spread {np.ptp(r):.3f}); after 0/20/50/100/200/400 ms " + " ".join(f"{lv(h, e + int(m * SR / 1000)) - np.mean(r):+.2f}" for m in (0, 20, 50, 100, 200, 400)) + " dB")
