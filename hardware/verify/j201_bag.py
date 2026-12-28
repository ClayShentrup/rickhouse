"""How many J201s to buy, and what the two readings are worth (SPDX-License-Identifier: AGPL-3.0-or-later), 2026-12-25.
The guide measures each part twice: drain on +9 V, gate on the battery's minus, source through 1.00k and then 10.0k. From the two voltages come beta and |Vp| (DESIGN.md, "J201 parts"). Two halves of a
pair may truly differ by TRUE (pairs.py's RULE). What the readings show may differ by less, READ, because each reading carries an error of its own:
  - each voltage is shown to 1 mV (a 2000-count meter on its 2 V range) and may be one count off;
  - the parts are not at quite the same temperature: +-1 K each (-2.5 mV/K, -0.5 %/K);
  - the meter's scale (1 %) and the jig's resistors (1 % each) are wrong by the same amount for every part, so little of that is left in a difference.
Errors are drawn evenly up to those sizes. Judged: no pair the guide accepts differs by more than TRUE in |Vp|; 99 % of them are within TRUE in beta; and the worst of them, by the difference in gate voltage at the pair's
working current and by beta, still pass pairs.py's limits (H2 -35 dB; the gain's 0.5 dB for 99 %).
The spread inside one bag is an assumption; no sheet gives one. |Vp| 0.30 to 1.50 V and an IDSS of 0.2 to 1.0 mA are the sheet's; beta 0.75 to 1.66 mA/V^2 takes in the other maker's typical part. "even": anywhere in there,
independently; "bell": bell-shaped, those ends at two sigma. A bag is enough if it holds two pairs without a part in common and three more parts inside the accept window (Q1, Q2, Shade). One bag's parts usually come from one
batch and are closer together than either.
  j201_bag.py        exit 1 if a pair the guide accepts can be too far apart, or if BAG parts are enough in under 90 % of the bags of either spread"""
import sys, numpy as np
BAG = 30
import pairs as P
TRUE = P.RULE; READ = P.READ; R1, R2 = 1.0e3, 10.0e3; W = dict(beta=(0.92, 1.66), vp=(0.30, 1.15)); S = dict(beta=(0.75, 1.66), vp=(0.30, 1.50)); rng = np.random.default_rng(20261225)
def ids(b, v): return b * v * v
def inside(b, v): i = ids(b, v); return (b >= W["beta"][0]) & (b <= W["beta"][1]) & (v >= W["vp"][0]) & (v <= W["vp"][1]) & (i >= 0.2) & (i <= 1.0)
def vs(b, v, R): k = 1 / (b * 1e-3 * R); return v + k / 2 - np.sqrt(k * v + k * k / 4)   # beta (Vp - Vs)^2 = Vs / R, mA/V^2 and V
def read(b, v, jig, k=1.0, worst=None):
    """what the builder writes down for parts b, v on one jig (scale, r1, r2); k: the size of the errors of the single readings"""
    s, r1, r2 = jig; e = (lambda: rng.uniform(-1, 1, b.shape)) if worst is None else (lambda q=iter(worst): next(q))
    dT = k * e(); bt, vt = b * 1.01 ** (-0.5 * dT), v + 2.5e-3 * dT * -1
    v1, v2 = (np.round(1e3 * s * vs(bt, vt, R) + k * e()) / 1e3 if k else s * vs(bt, vt, R) for R in (R1 * r1, R2 * r2))
    i1, i2 = v1 / R1, v2 / R2; bm = ((np.sqrt(i1) - np.sqrt(i2)) / (v2 - v1)) ** 2; return bm * 1e3, v1 + np.sqrt(i1 / bm)
def jigs(n): return [1 + rng.uniform(-.01, .01, n) for _ in range(3)]
def draw(kind, shape):
    b, v = np.empty(shape), np.empty(shape); todo = np.ones(shape, bool)
    while todo.any():
        n = todo.sum(); mid = lambda a: ((a[0] + a[1]) / 2, (a[1] - a[0]) / 4)
        b[todo], v[todo] = (rng.normal(*mid(S["beta"]), n), rng.normal(*mid(S["vp"]), n)) if kind == "bell" else (rng.uniform(*S["beta"], n), rng.uniform(*S["vp"], n)); i = ids(b, v)
        todo = ~((b >= S["beta"][0]) & (b <= S["beta"][1]) & (v >= S["vp"][0]) & (v <= S["vp"][1]) & (i >= 0.2) & (i <= 1.0))
    return b, v
def alike(b1, v1, b2, v2, lim): return (np.abs(v1 - v2) <= lim[0] + 1e-9) & (np.abs(b1 - b2) / np.minimum(b1, b2) <= lim[1] + 1e-9)
def two_pairs(M):
    """does this bag's table of who matches whom hold two pairs without a part in common?"""
    e = np.argwhere(np.triu(M, 1)); return any(len({*x, *y}) == 4 for i, x in enumerate(e) for y in e[i + 1:])
def enough(b, v):
    a = inside(b, v); return a.sum() >= 7 and two_pairs(alike(b[:, None], v[:, None], b[None], v[None], READ) & a[:, None] & a[None])
if __name__ == "__main__":
    n = 1500000; bad = 0; b, v = draw("even", (n,)); b2 = b * (1 + rng.uniform(-.3, .3, n)); v2 = v + rng.uniform(-.07, .07, n); j = jigs(n); r, q = read(b, v, j), read(b2, v2, j)
    ok = inside(*r) & inside(*q) & alike(*r, *q, READ); b, v, b2, v2 = (x[ok] for x in (b, v, b2, v2)); r, q = [x[ok] for x in r], [x[ok] for x in q]; dv, db = 1e3 * np.abs(v - v2), np.abs(b - b2) / np.minimum(b, b2)
    ev, eb = 1e3 * np.abs((q[1] - r[1]) - (v2 - v)), np.abs(q[0] / r[0] - b2 / b); print(f"the difference of two parts is read wrong by {np.percentile(ev, 95):.0f} mV (95 %), {ev.max():.0f} mV at most, and beta's by {np.percentile(eb, 95):.1%}, {eb.max():.1%} at most")
    f = np.mean(db <= TRUE[1]); bad += dv.max() > 1e3 * TRUE[0] or f < .99
    print(f"read as alike within {1e3 * READ[0]:.0f} mV and {READ[1]:.0%} ({ok.sum()} pairs): truly within {dv.max():.1f} mV (asked {1e3 * TRUE[0]:.0f}); beta within {TRUE[1]:.0%} for {f:.1%} of them (asked 99 %), {db.max():.1%} at most")
    for p, I in ((3, .136), (4, .208)):
        o = np.abs(v - np.sqrt(I / b) - v2 + np.sqrt(I / b2)); H = []
        for i in (int(np.argmax(o)), int(np.argmax(db))):
            m, w = dict(beta=b[i], vp=-v[i]), dict(beta=b2[i], vp=-v2[i]); c, c0 = P.curve(p, m, w), P.curve(p, m, m); H.append((c[1], abs(20 * np.log10(abs(c[0] / c0[0])))))
        g = np.percentile(np.abs(10 * np.log10(b2 / b)), 99); ko = max(h for h, _ in H) > -35 or g > .5; bad += ko
        print(f"  Q{p}: gate voltages at {I} mA apart by {1e3 * np.percentile(o, 99):.0f} mV (99 %), {1e3 * o.max():.0f} at most; H2 of the two worst pairs {H[0][0]:.1f} and {H[1][0]:.1f} dB (-35); gain {max(x for _, x in H):.2f} dB at most, {g:.2f} for 99 % (0.5){'  FAIL' if ko else ''}")
    for kind in ("even", "bell"):
        row = {}
        for N in (15, 20, 25, 30, 40, 50):
            m = 2000; B, V = draw(kind, (m, N)); rb, rv = read(B, V, [x[:, None] for x in jigs(m)]); row[N] = np.mean([enough(a, c) for a, c in zip(rb, rv)])
        B, V = draw(kind, (200000,)); print(f"{kind} spread: {np.mean(inside(B, V)):.0%} of the parts pass the window; a bag is enough in, by its size: " + "  ".join(f"{N}: {x:.0%}" for N, x in row.items())); bad += row[BAG] < .9
    print(f"j201_bag: {'FAIL' if bad else 'PASS'}"); sys.exit(1 if bad else 0)
