"""Sample class labels, as the siblings measure them (SPDX-License-Identifier: AGPL-3.0-or-later): THD of a 196 Hz tone at
medium picking (0.1 of full scale at the jack = 0.16 V peak on the family's 1.6 V full-scale convention), cab off (speaker
terminals), effects off, settled 0.6-1.6 s. Under 5 % Clean, 5-15 % Edge of breakup, 15-30 % Crunch, over 30 % Heavy crunch."""
import sys, json, numpy as np
import tran, di
def medium_thd(kn, f=196.0, a=0.16):
    sr = 48000; t = np.arange(int(1.7 * sr)) / sr
    jack = a * np.sin(2 * np.pi * f * t) * np.minimum(1, t / 0.02)
    emf = jack / abs(di.h_rickhouse(np.array([f]))[0]); emf = np.concatenate([np.zeros(int(1.0 * sr)), emf])
    r = tran.run_segment(emf, dict(kn, reverb=0), probes=("po", "sk"), tag="thd")
    y = (r["po"] - r["sk"])[int(1.6 * sr):int(2.6 * sr)]; y = y - y.mean()
    Y = np.abs(np.fft.rfft(y * np.blackman(len(y)))) ** 2; fr = np.fft.rfftfreq(len(y), 1 / sr)
    H = [Y[np.abs(fr - k * f) < 5].sum() for k in range(1, 60)]
    return 100 * np.sqrt(sum(H[1:]) / H[0])
def character(kn):
    d = medium_thd(kn)
    return ("Clean" if d < 5 else "Edge of breakup" if d < 15 else "Crunch" if d < 30 else "Heavy crunch"), d
if __name__ == "__main__":
    for a in sys.argv[1:]:
        print(a, character(json.loads(a)))
