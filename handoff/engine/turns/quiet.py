"""quiet.py NAME [-v] : the gate ahead of any render. Level change of every move of a turn in quiet playing, by arithmetic, against 3 dB. It may refuse a ladder but never passes one where the driver clips: at 2-3 (10/10) the engine reads up to .09 above it, so the grid decides. At each pair all decks
together, and each deck early or late, its own move and the rest's. Nominal within .95, with real tolerances at their worst ends within 1.00.
Tolerance: TOL % per resistor (.21: 0.1 % and 25 ppm/C over 45 C). A and B are chains (position k + 1 adds a resistor to position k), C and D have resistors of their own."""
import json, sys, math, os
HERE = os.path.dirname(os.path.abspath(__file__)); T = float(os.environ.get("TOL", ".21")) / 100; G = (3320, 1000, 1000, 11000); SG = (-1, 1, 1, -1)
rd = lambda d: (1 - 10 ** (-abs(d) / 20)) / (1 - 10 ** (-3 / 20))
def step(i, r, s):   # level step of deck i from r to s ohms, and the most it can be off, dB
    x, y = (max(v, 1e-9) / G[i] for v in (r, s)); x = 0 if r <= 1 else x; y = 0 if s <= 1 else y; d = 20 * math.log10((1 + y) / (1 + x)); k = 8.686 * T; p = abs(y / (1 + y) - x / (1 + x))
    return SG[i] * d, k * (p + abs(x / (1 + y) - x / (1 + x)) + abs(y - x) / (1 + y)) if i < 2 else k * (p + x / (1 + x) + y / (1 + y))
def moves(Q):
    for p in range(len(Q) - 1):
        s = [step(i, Q[p][i], Q[p + 1][i]) for i in range(4)]
        for n, w in [("all together", range(4))] + [(f"{c} alone", (i,)) for i, c in enumerate("ABCD")] + [(f"all but {c}", [j for j in range(4) if j != i]) for i, c in enumerate("ABCD")]:
            d = sum(s[i][0] for i in w); e = sum(s[i][1] for i in w); yield p, n, d, rd(d), rd(abs(d) + e)
def gate(Q, name, verbose=False):
    m = list(moves(Q)); bad = [v for v in m if v[3] > .95 or v[4] > 1]
    for p, n, d, r, z in (m if verbose else bad): print(f"{'FAIL' if r > .95 or z > 1 else 'PASS'} quiet {name} {p}-{p + 1} {n:12s} {d:+.3f} dB, {r:.3f} nominal, {z:.3f} at the ends")
    a, b = max(m, key=lambda v: v[3]), max(m, key=lambda v: v[4]); print(f"quiet {name}: {len(bad)} of {len(m)} moves over; highest nominal {a[3]:.3f} ({a[0]}-{a[0] + 1} {a[1]}), at the ends {b[4]:.3f} ({b[0]}-{b[0] + 1} {b[1]})", flush=True); return not bad
def must(Q, name):   # called by every tool that renders a ladder (clipmap, holdtol, halves12p, steps12p): a refused ladder is not rendered. Judged at 0.1 % per resistor
    global T; was, T = T, .001; ok = gate(Q, name); T = was
    if not ok: raise SystemExit(f"NOT RENDERED: the arithmetic gate refuses {name}")
def header(cli):   # the ladder a built tree carries, from its RickhouseValues.h
    import re; s = open(os.path.join(os.path.dirname(os.path.abspath(cli)), "source/dsp/RickhouseValues.h")).read(); return [list(r) for r in zip(*([float(v) for v in re.search(r"double %s\[12\] = \{([^}]*)\}" % n, s).group(1).split(",")] for n in ("RPDX", "RS1X", "RS1AF", "RS1DT")))]
if __name__ == "__main__": sys.exit(not gate(json.load(open(f"{HERE}/{sys.argv[1]}.json")), sys.argv[1], "-v" in sys.argv))
