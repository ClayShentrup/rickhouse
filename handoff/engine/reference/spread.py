"""spread.py NAME PAIR..: each 0.1 % resistor of decks A to D and their legs at its end (.2125 %, and .05 ohm of contact on the deck's own), one at a time, both ends; the pair's highest reading by the map (every STRIDE-th moment). Root-sum-square of each part's larger rise, all at their worst ends together, and the limit .93 less the root-sum-square"""
import sys, os, json, subprocess, numpy as np; nm, *PP = sys.argv[1:]; from lsearch import *
f = O + f"search/{nm}.json"; Q = json.load(open(f if os.path.exists(f) else O + nm + ".json")); TOL = .002125; LEGS = ("RPD0", "RS1AG", "RS1G", "RS1C", "RS1DB"); ST = int(os.environ.get("STRIDE", 8))
def run(q, p, legs):
    h = __import__("hashlib").md5(json.dumps(["c", q, legs, ST]).encode()).hexdigest()[:12]; c = O + f"search/s{h}.npy"
    if not os.path.exists(c):
        t = O + f"search/t{os.getpid()}"; r = subprocess.run(["nice", "-n", "10", O + "clipmap_c", H + "rickhouse-w/hardware/verify/clip_chord.txt", t], capture_output=True, text=True, env={**os.environ, "CPD0": "25", "STRIDE": str(ST), "PERIODS": "300", "DECKS": " ".join(f"{v:.9g}" for s in q for v in s), **{f"LEG_{k}": repr(v) for k, v in legs.items()}}); assert r.returncode == 0 and "unsolved=0\n" in r.stderr, r.stderr[-300:]
        np.save(c, np.fromfile(t, np.float32).reshape(2, 11, 4, 873, 2)); os.remove(t)
    z = np.load(c); return z[..., 0]
for p in map(int, PP):
    q0 = [list(Q[p]), list(Q[p + 1])]; x0 = run(q0, p, {}); at = np.unravel_index(x0.argmax(), x0.shape); base = float(x0.max()); print(f"== {nm} {p}-{p + 1}: nominal {base:.4f}, {tops(np.stack([x0, x0], -1), p, 1)[0]}", flush=True); rise = {}
    parts = [("deck " + "ABCD"[j] + f" at {p + e}", (e, j)) for j in range(4) for e in (0, 1) if Q[p + e][j] > 1.01] + [(l, l) for l in LEGS]
    def moved(w, s):   # every part named in w at its end s[part]
        q = [list(a) for a in q0]; legs = {}
        for n, k in w:
            if isinstance(k, str): legs[k] = 1 + s[n] * TOL
            else: q[k[0]][k[1]] = q0[k[0]][k[1]] * (1 + s[n] * TOL) + s[n] * .05
        return q, legs
    end = {}
    for n, k in parts:
        r = {s: run(*(lambda m: (m[0], p, m[1]))(moved([(n, k)], {n: s}))) for s in (1, -1)}; d = {s: float(r[s].max()) - base for s in r}; end[n] = max(d, key=d.get); rise[n] = max(d.values()); print(f"   {n:12s} high end {d[1]:+.4f}  low end {d[-1]:+.4f}   (at the nominal's own peak {float(r[1][at]) - base:+.4f} {float(r[-1][at]) - base:+.4f})", flush=True)
    rss = float(np.sqrt(sum(max(v, 0) ** 2 for v in rise.values()))); m = moved(parts, end); allw = float(run(m[0], p, m[1]).max()); print(f"   {nm} {p}-{p + 1}: root-sum-square {rss:.4f}; nominal + it {base + rss:.4f}; all at their worst ends together {allw:.4f} ({allw - base:+.4f}); limit for the map .93 - {rss:.4f} = {.93 - rss:.4f}", flush=True)
