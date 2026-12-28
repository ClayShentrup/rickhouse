"""clipmap.py PAIR..: where in the hard chord's period a Clip turn leaves most (clipmap.cpp, 25 uF, only the mean of CJO's charge put right). It judges nothing. clipmap_out/<p>.f32 (every reading), <p>.txt (every contact's reading against the moment, every fourth), stdout: the peaks within 15 % of the pair's highest"""
import sys, os, json, subprocess, numpy as np; O = os.path.dirname(os.path.abspath(__file__)) + "/"; W = os.environ.get("WAVEFILE") or O + "waves/w10.txt"; D = O + os.environ.get("MAPDIR", "clipmap_out/"); N = 873; P = 1e3 / 55
Q = json.load(open(O + os.environ.get("LADDER", "search/P7.json"))); import quiet; quiet.must([q[:4] for q in Q], os.environ.get("LADDER", "search/P7.json")); NAME = [f"{d} {s}" for d in "ABCDE" for s in ("late", "early")] + ["all together"]; TIMES = [sorted((0.0, 20.0, g, 20 + g)) for _ in "ABCDE" for g in (5.0, -5.0)] + [[0.0, 20.0]]; TIMES = [[t - min(0, x[0]) for t in x] for x in TIMES]
who = lambda v, k: "all" if v == 10 else (NAME[v][0] if k in ((1, 3) if v % 2 == 0 else (0, 2)) else "".join(c for c in "ABCDE" if c != NAME[v][0]))
if os.environ.get('SPLIT'):   # B and C on two decks each (as the circuit has them): one contact joins them, the last one parts them
    for v in (2, 4): TIMES[v] = [0.0, 20.0, 25.0]; TIMES[v + 1] = [0.0, 5.0, 25.0]
    who1 = who; who = lambda v, k: who1(v, k) if v not in (2, 3, 4, 5) else (('all', ''.join(c for c in 'ABCDE' if c != NAME[v][0]), NAME[v][0]) if v % 2 == 0 else (NAME[v][0], ''.join(c for c in 'ABCDE' if c != NAME[v][0]), 'all'))[k]
def make(p, tag="", **env):
    f = D + f"{p}{tag}.f32"
    if not os.path.exists(f):
        r = subprocess.run((["nice", "-n", "10"] if os.nice(0) < 10 else []) + [O + os.environ.get("CMAP", "clipmap"), W, f + ".part"], capture_output=True, text=True, env={**os.environ, "CPD0": os.environ.get("CPD0", "50"), "DECKS": " ".join(f"{v:.9g}" for s in (Q[p], Q[p + 1]) for v in s), **env}); open(D + f"{p}{tag}.log", "w").write(r.stderr); assert r.returncode == 0 and "unsolved=0\n" in r.stderr, r.stderr[-400:]; os.rename(f + ".part", f)
    return np.fromfile(f, np.float32).reshape(2, 11, 4, N, 2)
def peaks(z):   # local maxima round the period, of one contact
    x = z[:, 0]; return [m for m in range(N) if x[m] >= x[m - 1] and x[m] > x[(m + 1) % N]]
if __name__ == "__main__":
    for p in map(int, sys.argv[1:]):
        z = make(p); top = z[..., 0].max(); L = []
        for d in range(2):
            for v in range(11):
                for k, t in enumerate(TIMES[v]):
                    for m in peaks(z[d, v, k]):
                        x, w = z[d, v, k, m]
                        if x >= .85 * top: y = z[d, v, k, :, 0]; hw = next((i for i in range(1, N // 2) if y[(m + i) % N] < .9 * x), N) + next((i for i in range(1, N // 2) if y[(m - i) % N] < .9 * x), N) - 1; L.append((x, d, v, k, t, m, w, hw))
        L.sort(reverse=True); print(f"== {p}-{p + 1}: highest {top:.3f}; {len(L)} peaks within 15 % of it. Turn, the contact, moment of the turn's start (part of the period, the chord file's point), the contact's own moment, worst 1 ms begins, width at 90 % of the peak")
        for x, d, v, k, t, m, w, hw in L[:40]: print(f"  {x:.3f}  {'up  ' if d == 0 else 'down'} {NAME[v]:12s} {who(v, k):4s} at {t:4.0f} ms  start {m / N:.4f} ({m:3d})  contact {(m / N + t / P) % 1:.4f}  {w:.2f} ms  {hw * P / N * 1e3:5.0f} us")
        with open(D + f"{p}.txt", "w") as f:
            cols = [(d, v, k) for d in range(2) for v in range(11) for k in range(len(TIMES[v]))]; f.write("point moment " + " ".join(f"{'up' if d == 0 else 'down'}:{NAME[v].replace(' ', '_')}:{who(v, k)}@{TIMES[v][k]:.0f}" for d, v, k in cols) + "\n")
            for m in range(N): f.write(f"{m} {m / N:.4f} " + " ".join(f"{z[d, v, k, m, 0]:.3f}" for d, v, k in cols) + "\n")
