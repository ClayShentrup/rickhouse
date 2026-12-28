"""The +-15 V regulators' ripple at the speaker: supply_hum's 'real' rails leave both ideal. Reservoir ripple from the whole amp idling on its transformer, times the sheets' rejection (typical, no ADJ capacitor), times the rails' way to the speaker; added in amplitude to supply_hum's lines (worst phase). hum15.py TREE"""
import json, os, sys, numpy as np
T = os.path.expanduser(sys.argv[1]); sys.path[:0] = [T + "/hardware/verify", T + "/tools"]
import tran, supply_hum as SH
from spice import run, wr, N, D
SR = SH.SR; REJ = dict(p=57 - 20 * np.log10(1.5), n=60 - 20 * np.log10(1.5))   # dB at 120 Hz: TI LM317 (10 V out) 57, onsemi LM337 (10 V out) 60; at 15 V out 3.5 dB less. No minimum in either sheet: 10 dB worse is printed beside
O = T + f"/work/hum15_{N.src_hash()}.npz"
if not os.path.exists(O):
    r = tran.run_segment(np.zeros(3 * SR), {}, probes=("po", "sk", "vpr", "vnr"), tag="hum", build_kw=dict(rails="real"), level=False); np.savez(O, **{k: r[k] for k in ("po", "sk", "vpr", "vnr")})
z = np.load(O); cut = slice(-int(1.05 * SR), -int(.05 * SR)); H = [60 * k for k in range(1, 18)]
rip = {}
for k in ("vpr", "vnr"): F, A = SH.spectrum(z[k][cut] - z[k][cut].mean()); rip[k] = [SH.tone(F, A, h) for h in H]; print(f"RIPPLE {k}: mean {z[k][cut].mean():.2f} V; 60 / 120 / 180 / 240 Hz " + " ".join(f"{1e3 * v:.2f}" for v in rip[k][:4]) + " mV rms")
L = json.load(open(T + "/work/supply_hum_lines.json"))
for nm, o in L.items():
    kn = json.loads(nm.replace("defaults ", "")); g = {}
    for k, c in (("vpr", "VP15 vp15 0 15.0"), ("vnr", "VN15 vn15 0 -15.0")):
        t = N.build(kn, source="jack", supply="dc"); assert t.count(c) == 1 and t.count("VJACK jk 0 DC 0 AC 1") == 1; t = t.replace("VJACK jk 0 DC 0 AC 1", "VJACK jk 0 DC 0").replace(c, c + " AC 1")
        d, _ = run(t + "\n.ac dec 60 20 2k\n.control\nrun\nwrdata @D@/a.txt vm(po,sk)\n.endc\n.end\n", "h15"); f, (y,) = wr(d + "/a.txt", 1); g[k] = np.interp(H, f, y)
    for bad in (0, 10):
        c = n = 0; w = []
        for i, (h, v, _, hiss, _) in enumerate(o["rows"]):
            a = 10 ** (v / 20); b = [rip[k][i] * 10 ** (-(REJ[q] - bad) / 20) * g[k][i] for k, q in (("vpr", "p"), ("vnr", "n"))]; s = SH.dbv(a + sum(b)); th = SH.spl(s) - SH.threshold(h); n += 1; c += s - hiss >= -10 and th >= -10; w.append((h, v, SH.dbv(b[0]), SH.dbv(b[1]), s, round(s - hiss, 1), round(th, 1)))
        print(f"HUM15 {nm[:44]} rejection {'typical' if not bad else 'typical less 10 dB'}: {c} of {n} count; nearest to the threshold {max(w, key=lambda q: q[6])}; nearest to the hiss {max(w, key=lambda q: q[5])}  (Hz, dBV from the +22 V, from +15, from -15, all, over the hiss, over the threshold)")
print("HUM15 DONE")
