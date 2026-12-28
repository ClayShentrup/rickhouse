"""pairphon.py REF Q0 WAV..: phon of single picks at the speaker's terminals with the family's ruler (~/amp-coord/phonfast.py). Each WAV: 48 kHz, terminal volts, the pick's position at sample Q0; REF = volts rms that count as 80 and 100 dB. Prints 0-20 and 20-100 ms at both. STUDY"""
import sys, os, json, tempfile, importlib, numpy as np
Q0 = int(sys.argv[2]); ref = float(sys.argv[1]); d = tempfile.mkdtemp(prefix="pairphon_"); json.dump({"p": [[Q0, 18000]]}, open(d + "/pos.json", "w")); os.environ["POS"] = d + "/pos.json"
sys.dont_write_bytecode = True; sys.path.insert(0, os.path.expanduser("~/amp-coord")); import phonfast as P, soundfile as sf; os.remove(d + "/pos.json"); os.rmdir(d); Z = P.Z; J = []; ws = sys.argv[3:]
for w in ws:
    y, sr = sf.read(w); assert sr == 48000 and y.ndim == 1, w; y = np.concatenate([np.zeros(9600), y, np.zeros(9600)])   # silence ahead and behind, as the ruler's own cut has
    for spl in (80, 100): s, _, _ = Z._third_octave_levels(y * 2e-5 * 10 ** (spl / 20) / ref, 48000); J.append((w, spl, Z._main_loudness(s, "free")))
for (w, spl, _), c in zip(J, P.nl([j[2] for j in J])):
    N = Z._temporal_weighting(Z._calc_slopes(c)[0])[::4]; t = np.arange(len(N)) * .002 - (Q0 + 9600) / 48000; print(f"{os.path.basename(w)[:-4]:34s} at {spl:3d}: 0-20 ms {P.ph(float(N[(t >= 0) & (t < .02)].mean())):7.2f}   20-100 ms {P.ph(float(N[(t >= .02) & (t < .1)].mean())):7.2f}")
