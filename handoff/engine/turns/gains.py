# gains.py: the Clip map at other Gains, on the wave the amp WITH the soft-note set gives Clip there (gaowave). Per pair two runs: every deck single (a), B and C on two decks each (s); "any" = the higher of the two, "one" = without both of B's or C's decks together
import os, sys, subprocess, numpy as np
O = os.path.dirname(os.path.abspath(__file__)) + "/"; PY = sys.executable
JOBS = [("10", "10", p) for p in (10, 9, 8)] + [("2", "10", p) for p in (10, 9, 8, 5)] + [("5", "10", p) for p in (10, 9, 8)] + [("8", "5.3", p) for p in (10, 9, 8)] if len(sys.argv) < 2 else [(a.split("/")[0], a.split("/")[1], int(a.split("/")[2])) for a in sys.argv[1:]]
RD = '''
import sys, os, numpy as np; p = int(sys.argv[1]); sys.argv = ["x"]; import clipmap as C
z = C.make(p, os.environ.get("TAGG", ""))
'''
BIN = os.environ.get("GCMAP", "clipmap"); LAD = os.environ.get("GLADDER", "search/P7.json"); GPRE = os.environ.get("GPRE", "maps/")
for g, m, p in JOBS:
    D = f"{GPRE}g{g}m{m}/"; os.makedirs(O + D, exist_ok=True); env = {**os.environ, "JOIN": "none", "CPD0": "50", "LADDER": LAD, "MAPDIR": D, "CMAP": BIN, "WAVEFILE": O + os.environ.get("GWAVES", "waves/") + f"w{g}.txt", "MASTER": m, "OMP_NUM_THREADS": "1"}; env.pop("SPLIT", None)
    for tag, sp in (("a", {}), ("s", {"SPLIT": "1"})): subprocess.run([PY, "-c", RD, str(p)], cwd=O, env={**env, "TAGG": tag, **sp}, check=True)
    a, s = (np.fromfile(O + D + f"{p}{t}.f32", np.float32).reshape(2, 11, 4, 873, 2)[..., 0] for t in "as"); w = a.copy(); w[:, 2:6] = s[:, 2:6]; N = [f"{d} {q}" for d in "ABCDE" for q in ("late", "early")] + ["all together"]
    i = np.unravel_index(w.argmax(), w.shape); j = np.unravel_index(a.argmax(), a.shape); print(f"Gain {g} Master {m} Clip {p}-{p + 1}: one deck {w.max():.3f} ({'up' if i[0] == 0 else 'down'} {N[i[1]]}, contact {i[2] + 1}, start {i[3] / 873:.4f} ({i[3]})) | any case {max(w.max(), a.max()):.3f} (one deck each: {'up' if j[0] == 0 else 'down'} {N[j[1]]}, contact {j[2] + 1}, start {j[3]}: {a.max():.3f}) | together {a[:, 10].max():.3f}", flush=True)
