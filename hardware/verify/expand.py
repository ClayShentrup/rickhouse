"""The expansion check, level half (SPDX-License-Identifier: AGPL-3.0-or-later), 2026-12-23. A tone at the jack rises slowly from -60 to
-6 dBFS (1.6 V per full scale, tools/di.py's calibration) and falls back, so input level is continuous and a stage that stores
charge shows as a different level on the way down. Stiff supply (Sag has its own map). At each stage and at the speaker, per 20 ms:
the AC level; slope = its rise per dB of input over 4 dB. Printed: the largest slope going up with the input level it happens at, the smallest
slope (negative: the output falls as you play harder), and the largest difference down - up at the same input.
    expand.py NAME '{"gain": 10}' [NAME KNOBS ...] [--f 220] [--jobs 1] [--spread JSON]      -> work/expand/NAME_F.npz, kept until the sources change
    expand.py ladder [G,G,.. M,M,..]   the family's level ladder read from the same sweep, up to 0 dBFS, Sag 0 and Shade 0, over Gain and Master: at the speaker, the output may
                      fall by 0.270 dB per dB at most (over 3 dB of input) and lose 1.96 dB at most within any 12 dB of input (DESIGN.md, "The level ladder's limits")
    expand.py rise [--f 220] [--grid '{"gain": [2.5, 5, 7.5, 10], "clip": [0, 6, 11], "sag": [0, 5, 10]}'] [--base '{"master": 10}'] [--random 40] [--report]     (2026-12-24)
                      the family's rise check on the netlist: after 0.3 s at -60 dBFS the tone climbs 30 dB a second to -2 dBFS; the speaker's level may not rise faster than 1.15 dB per dB
                      over any 3 dB of input. Where a setting is over, the fair measure is a hard clipper at the jack through the amp's own small-signal response there: with the fundamental cut
                      by the tone controls its harmonics rise faster than the input too. Then the limit is that clipper's steepest rise + 0.15. Each run is kept until its own deck changes."""
import argparse, json, os, sys, numpy as np
from concurrent.futures import ThreadPoolExecutor
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE)); sys.path[:0] = [os.path.join(ROOT, "tools"), os.path.dirname(HERE)]
import tran, slot, netlist as N
SLOTS = 2; SR = 48000; LO, HI = -60.0, -6.0; TR = 1.0; T0 = 0.1; FS = 1.6; OUT = os.path.join(ROOT, "work", "expand")
PR = ("b1", "g2", "d2", "cp", "gja", "jo2", "cw", "so", "mx", "g4a", "d4b", "po", "sk", "vc")
SHOW = ("b1", "d2", "cp", "jo2", "cw", "so", "mx", "d4b", "spk")
def level(t):
    u = np.clip((t - T0) / TR, 0, 1) - np.clip((t - T0 - TR) / TR, 0, 1); return LO + (HI - LO) * u
def job(nm, kn, f, sp=None):
    fn = os.path.join(OUT, f"{nm}_{f:g}.npz"); src = N.src_hash() + json.dumps(sp or {}, sort_keys=True)
    if os.path.exists(fn) and str(np.load(fn)["src"]) == src and json.loads(str(np.load(fn)["kn"])) == kn: return dict(np.load(fn))
    t = np.arange(int((T0 + 2 * TR + 0.1) * SR)) / SR; x = FS * 10 ** (level(t) / 20) * np.sin(2 * np.pi * f * t)
    with slot.spice_slot(SLOTS): r = tran.run_segment(x, kn, probes=PR, supply="dc", source="jack", tag="exp", os_rate=2, build_kw=dict(jfets=sp) if sp else None)
    z = {k: r[k].astype(np.float32) for k in PR}; z["spk"] = (r["po"] - r["sk"]).astype(np.float32)
    np.savez(fn, src=src, kn=json.dumps(kn), stamp=r["_stamp"], secs=r["_secs"], **z); return dict(np.load(fn))
def curves(y, f):
    n = int(round(round(0.02 * f) / f * SR)); m = len(y) // n; s = y[:m * n].reshape(m, n).astype(float); L = level((np.arange(m) + 0.5) * n / SR)
    a = 10 * np.log10(np.mean((s - s.mean(1, keepdims=True)) ** 2, 1) + 1e-20); k = np.argmax(L); ok = L > LO + 0.5
    g = np.arange(LO + 1, HI - 0.9, 0.5); up = np.arange(m) <= k; dn = np.arange(m) >= k
    return g, np.interp(g, L[ok & up], a[ok & up]), np.interp(g, L[ok & dn][::-1], a[ok & dn][::-1])
def report(nm, z, f):
    print(f"{nm} {str(z['kn'])} {float(z['secs']):.0f} s   (max slope @ dBFS / min slope @ dBFS / down-up max, min)")
    for p in SHOW:
        g, u, d = curves(z[p], f); w = 8; s = (u[w:] - u[:-w]) / (g[w:] - g[:-w]); c = g[w // 2:-w // 2]; e = d - u; i, j = np.argmax(s), np.argmin(s)
        print(f"   {p:4s} {s[i]:5.2f} @{c[i]:6.1f}   {s[j]:5.2f} @{c[j]:6.1f}   {e.max():+5.2f} {e.min():+5.2f}   level {u[0]:6.1f} .. {u[-1]:6.1f}")
SLOPE, LOSS = -0.270, 1.96
def ladder(gs, ms):
    global HI
    HI = 0.0; bad = n = 0; os.makedirs(OUT, exist_ok=True); print("Gain Master | smallest slope, dB per dB, at dBFS | largest loss within 12 dB, dB")
    for g in gs:
        for m in ms:
            z = job(f"lad_g{g:g}m{m:g}", dict(gain=g, master=m, sag=0, shade=0), 220.0); x, u, d = curves(z["spk"], 220.0); n += 1
            s = (u[6:] - u[:-6]) / 3.0; k = int(np.argmin(s)); loss = max(float(u[max(0, j - 24):j + 1].max() - u[j]) for j in range(len(u))); ko = s[k] < SLOPE or loss > LOSS; bad += ko
            print(f"{g:4g} {m:6g} | {s[k]:+.3f} at {x[k] + 1.5:.1f} | {loss:.2f}{'  FAIL' if ko else ''}", flush=True)
    print(z["stamp"]); print(f"ladder: {'FAIL' if bad else 'PASS'}, {bad} of {n} settings past {SLOPE} dB per dB or {LOSS} dB"); return bad
RISE = 1.15
def deck_hash(kn):
    """the deck's own text and the device models: a part that changes only at other settings leaves this setting's run valid"""
    import hashlib
    t = [l for l in N.build(kn, source="jack", supply="dc").splitlines() if not l.startswith(("*", ".include"))]; return hashlib.sha256(("\n".join(t) + open(N.MODELS).read()).encode()).hexdigest()[:12]
def rises(y, f):
    """steepest rise (dB per dB over 3 dB of input) and the input level it is at: whole periods, about 40 ms, every 5 ms"""
    w = int(round(max(1, round(0.04 * f)) * SR / f)); a = np.arange(int(0.3 * SR) - w, len(y) - w, SR // 200); z = np.asarray(y, float)
    L = np.array([10 * np.log10(np.var(z[i:i + w]) + 1e-20) for i in a]); x = -60 + 30 * np.maximum((a + w / 2) / SR - 0.3, 0); g = np.arange(-60, x[-1], 0.15); L = np.interp(g, x[x > -60], L[x > -60])
    t = np.arange(-10, 11) * 0.15; s = np.convolve(L, t[::-1], "valid") / (t @ t); k = int(np.argmax(s)); return float(s[k]), float(g[k + 10]), float(s.min()), L
def clipper(kn, f):
    """steepest rise of a hard clipper at the jack followed by the amp's small-signal response at these knobs"""
    sys.path.insert(0, HERE); import ac as A
    h = np.arange(1, 40, 2) * f; fr, o = A.response(kn, ("po", "sk"), source="jack", f0=20, f1=20e3); H = np.interp(np.log(h), np.log(fr), np.abs(o["po"] - o["sk"]))
    d = np.arange(-6, 60, 0.15); u = np.sin(2 * np.pi * np.arange(4096) / 4096); L = np.array([10 * np.log10(np.sum((np.abs(np.fft.rfft(np.clip(10 ** (v / 20) * u, -1, 1)))[1:40:2] * H * (h < 20e3)) ** 2)) for v in d])
    t = np.arange(-10, 11) * 0.15; return float((np.convolve(L, t[::-1], "valid") / (t @ t)).max())
def rise(f, grid, base, nr, only):
    import itertools, hashlib
    os.makedirs(OUT, exist_ok=True); rng = np.random.default_rng(20261224); K = ("gain", "treble", "bass", "shade", "clip", "sag", "master"); e = lambda: float(rng.choice([0, 10])) if rng.random() < 0.4 else round(float(rng.uniform(0, 10)), 1)
    sets = [dict(base, **dict(zip(grid, v))) for v in itertools.product(*grid.values())] if grid else []
    for _ in range(nr): k = {q: e() for q in K}; k["master"] = max(k["master"], 1.0); k["clip"] = float(round(1.1 * k["clip"])); sets.append(k)
    bad = n = miss = 0; src = N.src_hash(); t = np.arange(int((0.3 + 58 / 30) * SR)) / SR; x = FS * 10 ** ((-60 + 30 * np.maximum(t - 0.3, 0)) / 20) * np.sin(2 * np.pi * f * t); rows = []
    for kn in sets:
        fn = os.path.join(OUT, "rise_" + hashlib.sha256((deck_hash(kn) + json.dumps(kn, sort_keys=True) + f"{f:g}").encode()).hexdigest()[:16] + ".npz")
        if not os.path.exists(fn):
            if only: miss += 1; continue
            with slot.spice_slot(SLOTS): r = tran.run_segment(x, kn, probes=PR, supply="dc", source="jack", tag="ris", os_rate=2)
            np.savez(fn, kn=json.dumps(kn), f=f, src=src, stamp=r["_stamp"], secs=r["_secs"], **{k: r[k].astype(np.float32) for k in PR})
        z = np.load(fn); s, at, lo, L = rises(z["po"] - z["sk"], f); lim = RISE; more = ""
        if s > RISE: c = clipper(kn, f); lim = max(1.0, c) + RISE - 1; more = f", a clipper there {c:.2f}"
        ko = s > lim; bad += ko; n += 1; print(f"  {'FAIL' if ko else 'ok  '} {f:g} Hz {' '.join(f'{k} {v:g}' for k, v in kn.items())}: {s:.3f} dB per dB at {at:.0f} dBFS (limit {lim:.2f}{more}); smallest {lo:+.2f}; {float(z['secs']):.0f} s", flush=True)
        if ko: print("        by stage: " + ", ".join(f"{p} {q[0]:.2f} at {q[1]:.0f}" for p in SHOW[:-1] for q in [rises(z[p], f)]), flush=True)
    if n: print("   " + str(z["stamp"]))
    print(f"expand rise {f:g} Hz: {'FAIL' if bad or miss or not n else 'PASS'}, {bad} of {n} settings over" + (f", {miss} not run" if miss else "")); return bad or miss or not n
if __name__ == "__main__":
    if sys.argv[1:2] == ["rise"]:
        ap = argparse.ArgumentParser(); ap.add_argument("_"); ap.add_argument("--f", type=float, default=220.0); ap.add_argument("--grid", type=json.loads, default=dict(gain=[2.5, 5, 7.5, 10], clip=[0, 6, 11], sag=[0, 5, 10])); ap.add_argument("--base", type=json.loads, default=dict(master=10))
        ap.add_argument("--random", type=int, default=40); ap.add_argument("--report", action="store_true"); a = ap.parse_args(); sys.exit(1 if rise(a.f, a.grid, a.base, a.random, a.report) else 0)
    if sys.argv[1:2] == ["ladder"]:
        q = [[float(v) for v in a.split(",")] for a in sys.argv[2:4]] or [[2.5, 5, 7.5, 10], [2, 6, 10]]; sys.exit(1 if ladder(*q) else 0)
    ap = argparse.ArgumentParser(); ap.add_argument("cases", nargs="+"); ap.add_argument("--f", type=float, default=220.0); ap.add_argument("--jobs", type=int, default=1); ap.add_argument("--spread", type=json.loads); ap.add_argument("--slots", type=int, default=2); a = ap.parse_args()
    SLOTS = a.slots; os.makedirs(OUT, exist_ok=True); cs = [(a.cases[i], json.loads(a.cases[i + 1])) for i in range(0, len(a.cases), 2)]
    with ThreadPoolExecutor(a.jobs) as ex:
        for (nm, kn), z in zip(cs, ex.map(lambda c: job(c[0], c[1], a.f, a.spread), cs)): report(nm, z, a.f); print("   " + str(z["stamp"]), flush=True)
