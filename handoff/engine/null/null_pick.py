"""null_pick.py REPO [SECONDS]: one hard guitar pick (red-rocks-riff, 15.99 s, .51 and 1.03 V at the jack; Gain, Master, Treble 10, Bass 0) through the circuit simulator (REPO/hardware/spice, by REPO/tools/tran.py) and through the engine, node by node.
Both get the same band-limited input. Prints per node the null (engine less circuit, dB, one constant delay and gain taken out as well) and how far the louder pick falls below the softer, 20 to 100 ms: circuit, engine, difference.
Needs: ngspice, ffmpeg, numpy, scipy; the engine with taps, built from the SAME commit:
  c++ -std=c++20 -O2 -DNDEBUG -ffp-contract=off -DRICKHOUSE_TAPS=1 -I REPO REPO/tools/rickhouse_cli.cpp -o REPO/build/rickhouse_cli_taps
Results of the circuit stay in work_null/ (named by the netlist), so a second run is quick."""
import sys, os, subprocess, tempfile, numpy as np; from scipy.signal import resample_poly
R = os.path.abspath(sys.argv[1]); SEC = float(sys.argv[2]) if len(sys.argv) > 2 else .5; HERE = os.path.dirname(os.path.abspath(__file__)); WD = HERE + "/work_null"; os.makedirs(WD, exist_ok=True); os.environ.setdefault("RH_WORK", WD)
sys.path[:0] = [R + "/tools", R + "/hardware", R + "/hardware/spice"]; import tran, netlist as N
KN = dict(gain=10, master=10, treble=10, bass=0, shade=5, clip=0, sag=0, reverb=0); P = "g1 d1 d2 gao jo2 cw g4a s4 d4b po spj sk".split(); LEAD, FS, UP = 2640, 48000, 8
y = np.frombuffer(subprocess.run(["ffmpeg", "-v", "error", "-i", R + "/docs/play/recordings/red-rocks-riff.opus", "-ac", "1", "-ar", str(FS), "-f", "f32le", "-"], check=True, capture_output=True).stdout, np.float32).astype(float)
q = int(15.99 * FS); n = int(SEC * FS); z = np.concatenate([np.zeros(LEAD - 240), y[q - 240:q - 240 + n]])[:n]; z[LEAD - 240:LEAD - 216] *= np.linspace(0, 1, 24); z /= np.abs(z).max(); L = {}
def fit(a, b):   # one constant delay (parts of a sample) and gain that bring b onto a
    A, B = np.fft.rfft(a - a.mean(), 2 * len(a)), np.fft.rfft(b - b.mean(), 2 * len(a)); f = np.arange(len(A)) / (2 * len(a)); c = np.fft.irfft(A * np.conj(B)); k = int(np.argmax(np.abs(c[:200]))) if np.abs(c[:200]).max() >= np.abs(c[-200:]).max() else int(np.argmax(np.abs(c[-200:]))) - 200
    e = lambda d: (lambda w: np.mean((a - a.mean() - w * (a - a.mean()).dot(w) / w.dot(w)) ** 2))(np.fft.irfft(B * np.exp(-2j * np.pi * f * d))[:len(a)]); g = np.linspace(k - 1, k + 1, 41); d = g[np.argmin([e(v) for v in g])]; g = np.linspace(d - .05, d + .05, 41); d = g[np.argmin([e(v) for v in g])]; return d / FS * 1e6, 10 * np.log10(e(d) / np.var(a) + 1e-30)
for v in (.51, 1.03):
    x8 = resample_poly(z * v, UP, 1); f = f"{WD}/{N.src_hash()}_{v}_{SEC:g}.npz"
    if not os.path.exists(f):
        o = tran.run_segment(x8, KN, sr=FS * UP, os_rate=1, probes=P, supply="xfmr", source="jack", tag="null"); k = len(o[P[0]]); np.savez(f, **{p: np.asarray(o[p]) for p in P})
    r = dict(np.load(f)); d = tempfile.mkdtemp(dir=WD); x8.astype(np.float32).tofile(d + "/i"); s = subprocess.run([os.environ.get("BIN", R + "/build/rickhouse_cli_taps"), d + "/i", d + "/o", str(FS * UP), "involts=1", "tap=" + ",".join(P)] + [f"{a}={b:g}" for a, b in KN.items()], check=True, capture_output=True, text=True); assert "unsolved=0" in s.stderr, s.stderr
    e = np.fromfile(d + "/o", np.float32).astype(float).reshape(-1, len(P)); e = {p: resample_poly(e[:, i], 1, UP)[:n] for i, p in enumerate(P)}; [os.remove(d + "/" + a) for a in "io"]; os.rmdir(d)
    r = {p: (a if len(a) < 1.5 * n else resample_poly(a, 1, round(len(a) / n)))[:n] for p, a in r.items()}
    for t in (r, e): t["speaker"] = t["spj"] - t["sk"]
    print(f"== {v} V, circuit {N.src_hash()}\n{'node':8s} {'mean, circuit':>13s} {'engine':>9s} {'null dB':>8s} {'delay us':>9s} {'then dB':>8s}")
    for p in P[:-2] + ["speaker"]:
        a, b = r[p][1200:n - 200], e[p][1200:n - 200]; dl, g = fit(a, b); print(f"{p:8s} {a.mean():13.4f} {b.mean():9.4f} {10 * np.log10(np.mean((a - b) ** 2) / np.var(a)):8.1f} {dl:9.2f} {g:8.1f}")
        for t, w in (("circuit", r), ("engine", e)): L[v, t, p] = 20 * np.log10(np.std(w[p][LEAD + 960:min(LEAD + 4800, n - 100)]))
print("louder pick less the softer, dB, 20 to 100 ms: circuit, engine, difference")
for p in P[:-2] + ["speaker"]: a, b = (L[1.03, t, p] - L[.51, t, p] for t in ("circuit", "engine")); print(f"{p:8s} {a:+.3f} {b:+.3f} {b - a:+.3f}")
