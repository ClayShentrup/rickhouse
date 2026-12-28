"""Does each Clip step hold the loudness and the distortion of Clip 0? (SPDX-License-Identifier: AGPL-3.0-or-later), 2026-12-24. Everything ahead of the Clip switch is the same at every step, so the whole
amp plays the four DIs once per setting of Gain, Treble, Bass (as far as node gao); then the deck's own lines from there to the mixer's output play that at every step and drive. The speaker is reached through
the rest of the amp's small-signal response: Master low, the power section not compressing, which is where a step's loudness shows the most.
Per setting: each DI's loudness against Clip 0, close-miked and at the speaker, at most 1 LU; its perceived distortion against the same setting 40 dB down, the mean over the DIs at most LIM dB from Clip 0's.
Over all settings: the mean loudness of a step at most 0.3 LU from Clip 0.
    clip_drive.py rec                      -> work/clipdrive/front_N.npz
    clip_drive.py run [--steps 1,..,10]     the steps as built -> work/clipdrive/N_STEP_*.npz, kept until the deck changes
    clip_drive.py report"""
import argparse, hashlib, json, os, sys, tempfile, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from spice import run, wr, N, D
import tran, slot, di, cab, measure as M, di_frames as F, ac, expand as E
SR = 48000; FS = 1.6; ROOT = os.path.dirname(os.path.dirname(HERE)); OUT = os.path.join(ROOT, "work", "clipdrive"); PM = M.PM; LIM = 0.5; LEAD, LEN, GAP = int(0.3 * SR), int(0.8 * SR), int(0.08 * SR); NM = list(F.DIS)
def sets():
    """the corner that set the drives before (Gain 8 to 10, tone controls at their defaults) and nine spread over the knobs"""
    r = np.random.default_rng(20261224); q = lambda a, b: [round(float(a + (b - a) * (k + u) / 9), 1) for k, u in zip(r.permutation(9), r.random(9))]; c = list(zip(q(1, 10), q(0, 10), q(0, 10), q(0, 10)))
    return [dict(gain=g, **{k: D.DEFAULTS[k] for k in ("treble", "bass", "shade")}) for g in (8.0, 9.0, 10.0)] + [dict(zip(("gain", "treble", "bass", "shade"), v)) for v in c]
def stim():
    x = np.zeros(LEAD + 4 * (LEN + GAP))
    for k, d in enumerate(NM): s = F.segment(d)[:LEN].copy(); s[-480:] *= np.linspace(1, 0, 480); x[LEAD + k * (LEN + GAP):][:LEN] = s
    return x
def H(kn, s=0): return E.deck_hash(dict(kn, clip=s, sag=0))
fn = lambda *a: os.path.join(OUT, "_".join(str(q) for q in a) + ".npz")
def ok(f, *a): return os.path.exists(f) and str(np.load(f)["src"]) == H(*a)
def rec():
    x = stim()
    for i, kn in enumerate(sets()):
        if ok(fn("front", i), kn): continue
        with slot.spice_slot(2): r = tran.run_segment(x, dict(kn, sag=0), probes=("gao",), supply="dc", source="jack", tag="cdr", os_rate=2)
        np.savez(fn("front", i), src=H(kn), kn=json.dumps(kn), stamp=r["_stamp"], gao=r["gao"]); print(f"kept {i} {kn}: {np.ptp(r['gao']):.2f} V at the pad, {r['_secs']:.0f} s  {r['_stamp']}", flush=True)
def bench(w, kn, step):
    """the deck's lines from the pad to the mixer's output, driven by w at gao: the mixer's output"""
    t = N.build(dict(kn, clip=step, sag=0), supply="dc").splitlines()
    i = [k for k, l in enumerate(t) if l.startswith("RPDX gao ")]; j = [k for k, l in enumerate(t) if l.startswith("CMTOP mx ")]; assert len(i) == len(j) == 1; d = tempfile.mkdtemp(); src = os.path.join(d, "w.txt"); di.write_source(src, w, SR)
    try: q, _ = run(f"* Clip's stages\n.include {N.MODELS}\nVP15 vp15 0 {D.VOP}\nVN15 vn15 0 {-D.VOP}\nVJF vj 0 {D.VJ}\n" + "\n".join(t[i[0]:j[0]]) + f"\nACD %v([gao]) cdsrc\n.model cdsrc filesource (file=\"{src}\" amploffset=[0] amplscale=[1] timeoffset=0 timescale=1 timerelative=false amplstep=false)\n"
                    f"RCD gao 0 1meg\n.options interp method=gear maxord=2 reltol=5e-4 abstol=1e-9 vntol=2e-6 itl4=40\n.save v(mx)\n.tran {1 / SR / 2:.12g} {len(w) / SR:.12g} 0 {1 / SR / 2:.12g}\n.control\nrun\nwrdata @D@/o.txt v(mx)\n.endc\n.end\n", "cdb")
    finally: __import__("shutil").rmtree(d)
    tt, (y,) = wr(os.path.join(q, "o.txt"), 1); __import__("shutil").rmtree(q); from scipy.signal import resample_poly
    g = np.arange(2 * len(w)) / SR / 2; return resample_poly(np.interp(g, tt, y), 1, 2)[:len(w)]
def runs(steps):
    for i, kn in enumerate(sets()):
        w = np.load(fn("front", i))["gao"]
        for s in [0] + steps:
            for lin in (0, 1):
                f = fn(i, s, "lin" if lin else "sig")
                if not ok(f, kn, s): y = bench(w * (0.01 if lin else 1), kn, s); np.savez(f, src=H(kn, s), mx=y.astype(np.float64))
        print(f"kept {i}", flush=True)
def tail():
    """mixer to speaker, small signal, as a filter on the 48 kHz blocks"""
    f, o = ac.response(dict(master=3, sag=0), ("mx", "po", "sk"), source="jack", f0=10, f1=23e3); H = (o["po"] - o["sk"]) / o["mx"]
    def go(y): n = 2 * len(y); q = np.fft.rfftfreq(n, 1 / SR); a = np.maximum(q, 10); return np.fft.irfft(np.fft.rfft(y, n) * (np.interp(a, f, H.real) + 1j * np.interp(a, f, H.imag)), n)[:len(y)]
    return go
def report():
    go = tail(); C = sets(); cut = lambda y, k: y[LEAD + k * (LEN + GAP):][:LEN + GAP]; T = {}; bad = n = 0
    def heard(i, s, lin): p = go(np.load(fn(i, s, lin))["mx"]); return p, cab.mic(p)
    for i, kn in enumerate(C):
        if not ok(fn(i, 0, "sig"), kn): continue
        p0, m0 = heard(i, 0, "sig"); _, l0 = heard(i, 0, "lin"); d0 = [M.pdl(cut(m0, k), 100 * cut(l0, k)) for k in range(4)]
        for s in range(1, D.CLIP_TOP + 1):
            if not ok(fn(i, s, "sig"), kn, s) or not ok(fn(i, s, "lin"), kn, s): continue
            p, m = heard(i, s, "sig"); _, l = heard(i, s, "lin"); lu = [PM.lufs(cut(a, k)) - PM.lufs(cut(b, k)) for a, b in ((m, m0), (p, p0)) for k in range(4)]; T[(s, i)] = (lu, float(np.mean([M.pdl(cut(m, k), 100 * cut(l, k)) - d0[k] for k in range(4)])))
    for s in range(1, D.CLIP_TOP + 1):
        q = {i: v for (a, i), v in T.items() if a == s}
        if not q: continue
        mean = float(np.mean([np.mean(v[0][:4]) for v in q.values()])); w = max(q, key=lambda i: max(map(abs, q[i][0]))); lo, hi = min(min(v[0]) for v in q.values()), max(max(v[0]) for v in q.values()); dp = max(q, key=lambda i: abs(q[i][1])); ko = abs(mean) > 0.3 or max(-lo, hi) > 1 or abs(q[dp][1]) > LIM; bad += ko; n += 1
        print(f"  {'FAIL' if ko else 'ok  '} Clip {s}, drive {D.clip_steps()[s][1]:+.3f} dB: loudness {mean:+.2f} LU on average, {lo:+.2f} to {hi:+.2f} (worst {C[w]}); distortion {q[dp][1]:+.2f} dB at most ({C[dp]}); {len(q)} settings")
    print(f"clip_drive: {'FAIL' if bad or n < D.CLIP_TOP else 'PASS'}, {bad} of {n} steps   netlist {N.src_hash()}"); return bad or n < D.CLIP_TOP
if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("what", choices=("rec", "run", "report")); ap.add_argument("--steps", type=lambda s: [int(v) for v in s.split(",")], default=list(range(1, D.CLIP_TOP + 1))); a = ap.parse_args(); os.makedirs(OUT, exist_ok=True)
    if a.what == "rec": rec()
    elif a.what == "run": runs(a.steps)
    else: sys.exit(1 if report() else 0)
