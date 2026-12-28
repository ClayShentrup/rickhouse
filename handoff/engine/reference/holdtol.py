"""holdtol.py NAME G/M ..: hold at every position, nominal (.20 mean, .80 single) and with real tolerances (root sum square over the four decks, .25 / .90).
Each deck's effect is rendered at +2 % and scaled to TOL % for the deck and its fixed partner at opposite ends (TOL = .21: 0.1 % parts and 25 ppm/C over 45 C)"""
from hold import *; import json
nm = sys.argv[1]; T = float(os.environ.get("TOL", ".21")); Q = json.load(open(O + nm + ".json")); import quiet; quiet.must([q[:4] for q in Q], nm); Q[0] = pos(0); bad = 0; f = T
for gm in sys.argv[2:]:
    wm = ws = (0, 0, 0)
    for k in (map(int, os.environ['ONLYK'].split()) if 'ONLYK' in os.environ else range(1, len(Q))):
        h = lambda s: hold(gm, [Q[k][i] * (1 + .02 * s[i]) for i in range(4)] + [Q[k][4]])[1]
        n = h((0,) * 4); e = np.array([h([float(i == j) for i in range(4)]) - n for j in range(4)]) * f   # deck x recording
        m, s = abs(n.mean()), np.abs(n).max(); mt = m + np.sqrt((e.mean(1) ** 2).sum()); st = (np.abs(n) + np.sqrt((e ** 2).sum(0))).max(); ma = m + np.abs(e.mean(1)).sum(); ok = m <= .2 and s <= .8 and mt <= .25 and st <= .9; bad += not ok; wm, ws = max(wm, (m, mt, k)), max(ws, (s, st, k))
        print(f"{'PASS' if ok else 'FAIL'} {nm} {gm} Clip {k:2d}: mean {n.mean():+.3f}, with tolerances {mt:.3f} (all at the worst ends {ma:.3f}) | largest single {n[np.abs(n).argmax()]:+.3f}, with tolerances {st:.3f} (all {(np.abs(n) + np.abs(e).sum(0)).max():.3f}) | 1 % parts instead: {m + (mt - m) / T:.3f} (all {m + np.abs(e.mean(1)).sum() / T:.3f}), {(np.abs(n) + np.sqrt((e ** 2).sum(0)) / T).max():.3f} (all {(np.abs(n) + np.abs(e).sum(0) / T).max():.3f})", flush=True)
N_ = len(os.environ["ONLYK"].split()) if "ONLYK" in os.environ else len(Q) - 1; print(f"hold {nm}, {T} % per resistor: {bad} failed of {N_ * len(sys.argv[2:])}")
