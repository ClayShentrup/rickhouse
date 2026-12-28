"""null.py REF [k=v engine extras]: the engine against a cached netlist run, node by node. The engine runs at 384 kHz on the same straight-line input ngspice's file source gives."""
import sys, os, re, json, subprocess, numpy as np
from scipy.signal import resample_poly, welch
W = os.path.expanduser("~/rickhouse-eng-work"); BIN = os.environ.get("BIN", W + "/bin/cli_taps")
ALL = "g1 d1 b1 tw g2f d2 cp gao gja s3 jo2 S1ai S1o S1c cw vdj vg vc env so mx g4a s4 d4b pinp po spj sk dps vps vns".split()
def engine(x, kn, taps=ALL, up=8, extra=()):
    n = len(x); xi = np.interp(np.arange(n * up) / up, np.arange(n), x); a = f"{W}/tmp/null{os.getpid()}"; xi.astype(np.float32).tofile(a + ".i")
    r = subprocess.run(["nice", "-n", "10", BIN, a + ".i", a + ".o", str(48000 * up), "involts=1", "tap=" + ",".join(taps)] + [f"{k}={v:g}" for k, v in kn.items()] + list(extra), capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    y = np.fromfile(a + ".o", np.float32).astype(float).reshape(-1, len(taps)); os.remove(a + ".i"); os.remove(a + ".o"); assert "guard_trips=0" in r.stderr, r.stderr
    global UNSOLVED; UNSOLVED = int(re.search(r"^unsolved=(\d+)$", r.stderr, re.M).group(1))   # (a build that doesn't say is no proof)
    return {t: resample_poly(y[:, i], 1, up)[:n] for i, t in enumerate(taps)}
def lag(a, b):
    """b's best delay (samples) and gain against a, from the spectra"""
    A, B = np.fft.rfft(a), np.fft.rfft(b); f = np.arange(len(A)) * 2 * np.pi / len(a); k = f < 2 * np.pi * 8000 / 48000; d = 0
    for _ in range(6):
        C = B[k] * np.exp(-1j * f[k] * d) * np.conj(A[k]); d += np.sum(f[k] * np.imag(C)) / np.sum(f[k] ** 2 * np.abs(C) + 1e-30)
    Bd = B * np.exp(-1j * f * d); g = np.real(np.vdot(Bd, A)) / np.real(np.vdot(Bd, Bd)); return d, g, np.fft.irfft(A - Bd, len(a)), np.fft.irfft(A - g * Bd, len(a))
db = lambda v: 20 * np.log10(max(v, 1e-12)); rms = lambda v: np.sqrt(np.mean(v ** 2))
def third(y, sr=48000):
    f, p = welch(y, sr, nperseg=8192); o = {}
    for k in range(-13, 13):
        c = 1000 * 2 ** (k / 3); m = (f >= c * 2 ** (-1 / 6)) & (f < c * 2 ** (1 / 6)); o[c] = 10 * np.log10(np.sum(p[m]) + 1e-20) if m.any() else -200
    return o
def show(r, e, a=19200):
    print("node      rms V   ref mean  eng mean   null dB  +delay us   dB  gain dB +gain")
    for t in ALL:
        if t not in r: continue
        x, y = r[t][a:].astype(float), e[t][a:]; mx, my = x.mean(), y.mean(); d, g, n0, n1 = lag(x - mx, y - my); s = rms(x - mx)
        print(f"{t:5s} {s:10.4f} {mx:10.4f} {my:9.4f} {db(rms(x - mx - y + my) / (s + 1e-15)):9.1f} {d / 48000 * 1e6:9.2f} {db(rms(n0) / (s + 1e-15)):7.1f} {db(abs(g)):7.3f} {db(rms(n1) / (s + 1e-15)):7.1f}")
    hot(r); x, y = spk(r, a), spk(e, a); tx, ty = third(x), third(y); m = max(tx.values()); d = {c: ty[c] - tx[c] for c in tx if tx[c] > m - 60}
    print("speaker thirds, engine - netlist (within 60 dB of the loudest): " + " ".join(f"{c:.0f}:{v:+.2f}" for c, v in d.items())); print(f"largest {max(d.values(), key=abs):+.2f} dB")
LIM = dict(thirds=0.25, lu=0.1, hd=1.0, squash=0.2)
HOT = "spj"   # the speaker's hot terminal, behind the output coil; "po", the chip's pin, only for references made before 2026-12-25, and the line says so
def spk(v, a=19200): return (np.asarray(v[HOT], float) - np.asarray(v["sk"], float))[a:]
def hot(r):
    global HOT; HOT = "spj" if "spj" in r else "po"; return "" if HOT == "spj" else "  [AT THE CHIP'S PIN, not the speaker]"
def lufs(y):
    import pyloudnorm, warnings; warnings.simplefilter("ignore")
    if len(y) < 19200: return db(rms(y))   # (under one 0.4 s block, the short onset clips: the plain level)
    return pyloudnorm.Meter(48000).integrated_loudness(y / 32)
def hd(y, n=9600, m=4800):
    """per sine: fundamental and harmonics 2 to 9 (dB re the fundamental) over its last 0.1 s but the 10 ms ramp"""
    import ref; o = []
    for i, (f, d) in enumerate(ref.HD):
        q = y[(i + 1) * n - 480 - m:(i + 1) * n - 480]; Q = np.abs(np.fft.rfft(q)) * 2 / m; h = [db(Q[k * f // 10]) for k in range(1, 10) if k * f < 16000]; o.append((f, d, h[0], [v - h[0] for v in h[1:]]))
    return o
def verdict(n, r, e):
    """one line: null (delay out), largest third, loudness, and for sines the harmonics within 60 dB of the fundamental"""
    note = hot(r); x, y = spk(r), spk(e); d, g, n0, n1 = lag(x, y); tx, ty = third(x), third(y); m = max(tx.values())
    # every third is judged. Where one is over the limit, the part of it that the test's own input explains is taken out and both figures are printed: ngspice's straight lines
    # between the file's samples and its steps leave a floor under a pluck's partials, seen already at Q1's gate. Its way to the speaker is the engine's gain there for a whisper of
    # added noise, so harmonics the amp makes itself are never taken for input
    big = [c for c in tx if tx[c] > m - 60 and abs(ty[c] - tx[c]) > LIM["thirds"]]
    if big and "g1" in r and "g1" in e:
        ac = lambda v: np.asarray(v, float)[19200:] - np.mean(np.asarray(v, float)[19200:]); u = np.random.default_rng(3).standard_normal(len(r["x"])) * 1e-5 * np.abs(r["x"]).max(); q = engine(r["x"] + u, json.loads(str(r["knobs"])), taps=["g1", HOT, "sk"])
        go, gi, gx, gy = third(spk(q) - y), third(ac(q["g1"]) - ac(e["g1"])), third(ac(r["g1"])), third(ac(e["g1"])); pw = lambda v: 10 ** (v / 10)
        for c in big:
            t0 = ty[c] - tx[c]; add = (pw(gx[c]) - pw(gy[c])) * pw(go[c] - gi[c]); ty[c] = 10 * np.log10(max(pw(ty[c]) + add, 1e-30)); note += f"  [{c:.0f} Hz at {tx[c] - m:.0f} dB: {t0:+.2f} dB as read, {ty[c] - tx[c]:+.2f} with the input's own difference taken out]"
    w = max((ty[c] - tx[c] for c in tx if tx[c] > m - 60), key=abs); L = lufs(y) - lufs(x)
    bad = [k for k, v in (("thirds", w), ("lu", L)) if abs(v) > LIM[k]]; t = f"{n:20s} null {db(rms(n0) / rms(x)):6.1f} dB (delay {d / 48000 * 1e6:5.2f} us out)  largest third {w:+.2f} dB  loudness {L:+.3f} LU"
    if n.split("/")[-1].startswith("hd_"):
        a, b = hd(x), hd(y); q = [(f, lv, k + 2, v - u, u) for (f, lv, _, p), (_, _, _, s) in zip(a, b) for k, (u, v) in enumerate(zip(p, s)) if u > -60]; z = max(q, key=lambda v: abs(v[3])); f0 = max((s[2] - p[2] for p, s in zip(a, b)), key=abs)
        t += f"  harmonics: {len(q)} over -60 dB, worst {z[3]:+.2f} dB (H{z[2]} of {z[0]} Hz at {z[1]} dBFS, {z[4]:.0f} dB)  fundamental {f0:+.3f} dB"
        if abs(z[3]) > LIM["hd"]: bad.append("hd")
    return t + ("  FAIL " + ",".join(bad) if bad else "  ok") + note
def squash(a, b):
    """Sag's squash on playing: the level of the run with Sag over the run without, by 50 ms frames within 30 dB of the loudest; the netlist's and the engine's"""
    n = 2400; hot(a[0]); f = lambda y: 10 * np.log10(np.mean(y[:len(y) // n * n].reshape(-1, n) ** 2, 1) + 1e-20); X, Y, U, V = f(spk(a[0])), f(spk(b[0])), f(spk(a[1])), f(spk(b[1])); k = Y > Y.max() - 30
    s, t = (X - Y)[k], (U - V)[k]; w = np.max(np.abs(t - s)); print(f"squash: netlist {s.mean():+.2f} dB mean, {s.min():+.2f} deepest; engine {t.mean():+.2f}, {t.min():+.2f}; largest frame difference {w:.3f} dB", "FAIL" if w > LIM["squash"] else "ok"); return w
def netlist():
    """the netlist the binary was generated from"""
    np.zeros(8, np.float32).tofile(W + "/tmp/h.i"); return re.search(r"netlist=(\w+)", subprocess.run([BIN, W + "/tmp/h.i", W + "/tmp/h.o", "48000"], capture_output=True, text=True).stderr).group(1)
def load(n):
    """NAME: the reference of the deck the tree builds now (deckkey.py); refs/DIR/FILE for an old one, announced as no proof"""
    import ref, deckkey, glob
    if "/" in n: print(f"*** {n}: by its place, not by its deck: not a proof ***"); r = np.load(f"{W}/refs/{n}.npz", allow_pickle=True); return {k: r[k] for k in r.files}
    if netlist() != ref.HASH: sys.exit(f"the binary comes from netlist sources {netlist()}, the tree has {ref.HASH}: regenerate and build")
    for f in sorted(glob.glob(f"{W}/refs/deck/{n}-????????????.npz")):
        r = np.load(f, allow_pickle=True); r = {k: r[k] for k in r.files}
        if deckkey.key(r["x"], json.loads(str(r["knobs"])), opts=json.dumps([json.loads(str(r["opts"])), ""], sort_keys=True)) == f[-16:-4]: return r
    return None
def table():
    """every finished reference of the binary's netlist, one line each, then Sag's squash on the pairs"""
    E = {}; print(f"netlist sources {netlist()}")
    for n in sorted({f[:-17] for f in os.listdir(f"{W}/refs/deck")}):
        if n.startswith("hum_") or n.endswith("_late") or n.startswith("floor_"): continue   # (their own readings: hum.py, floorref.py)
        r = load(n)
        if r is None: print(f"{n:20s} STALE: its deck is not the tree's: NOT DONE"); continue
        e = engine(r["x"], json.loads(str(r["knobs"])), taps=["g1", "po", "spj", "sk"]); print(verdict(n, r, e), f" unsolved={UNSOLVED}", flush=True)
        if "_sag" in n: E[n] = ({k: r[k] for k in ("po", "spj", "sk") if k in r}, e)
    for a, b in (("pz_sag10_long", "pz_sag0_long"), ("pz_sag10", "pz_sag0")):
        if a in E and b in E: print(a, end=" "); squash((E[a][0], E[a][1]), (E[b][0], E[b][1]))
        else: print(f"{a} / {b}: not both there yet, NOT DONE")
if __name__ == "__main__" and sys.argv[1] == "table": table(); sys.exit()
if __name__ == "__main__":
    r = load(sys.argv[1]); kn = json.loads(str(r["knobs"])); e = engine(r["x"], kn, extra=sys.argv[2:]); print(sys.argv[1], kn, str(r["supply"]), str(r["stamp"])); show(r, e); print(verdict(sys.argv[1], r, e), f" unsolved={UNSOLVED}")
