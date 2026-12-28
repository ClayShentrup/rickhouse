"""turns.py run [SHARD OF]: the family's fixed list for the turns of Clip's switch, first look: every pair, every deck alone and late or early, both ways, every second moment of the hard chord. What results/turns_read.csv holds is done already and is skipped;
new readings are added to maps/look/. turns.py read: the whole table and per pair the highest.
Environment: GLADDER (search/P7.json), LIST = "GAIN/MASTER .." and PAIRS = "0 1 .." to restrict, FRESH=1 to ignore the readings made before (for another ladder: also set GPRE to a new folder)."""
import os, sys, csv, subprocess, numpy as np; O = os.path.dirname(os.path.abspath(__file__)) + "/"; os.chdir(O); PY = sys.executable; GPRE = os.environ.get("GPRE", "maps/"); LAD = os.environ.get("GLADDER", "search/P7.json")
LIST = os.environ.get("LIST", " ".join([f"{g}/10" for g in (10, 8, 5, 2, .5, 1, 3, 3.75, 4, 6, 7, 8.5, 9, 9.25, 9.5)] + ["10/5.3", "8/5.3", ".5/5.3"])).split(); PAIRS = [int(p) for p in os.environ.get("PAIRS", "0 1 2 3 4 5 6 7 8 9 10").split()]
key = lambda gm, p: ("{:g}/{:g}".format(*map(float, gm.split("/"))), int(p)); D = lambda gm: O + GPRE + "look/g{:g}m{:g}/".format(*map(float, gm.split("/"))); FULL = lambda gm, p: O + GPRE + "g{:g}m{:g}/".format(*map(float, gm.split("/"))) + f"{p}a.f32"
OLD = {} if os.environ.get("FRESH") or LAD != "search/P7.json" else {key(r["setting"], r["pair"].split("-")[0]): (float(r["reading"]), r["turn"]) for r in csv.DictReader(open("results/turns_read.csv"))}
N = [f"{d} {q}" for d in "ABCDE" for q in ("late", "early")] + ["all together"]; RD = 'import sys, os; p = int(sys.argv[1]); sys.argv = ["x"]; import clipmap as C; C.make(p, "a")'
def have(gm, p): return os.path.exists(FULL(gm, p)) or os.path.exists(D(gm) + f"{p}a.f32")
if len(sys.argv) > 1 and sys.argv[1] == "run":
    i0, n = (int(sys.argv[2]), int(sys.argv[3])) if len(sys.argv) > 3 else (0, 1); J = [q for q in [(gm, p) for gm in LIST for p in PAIRS][i0::n] if not have(*q) and key(*q) not in OLD]; print(len(J), "to do", flush=True)
    for gm, p in J:
        os.makedirs(D(gm), exist_ok=True); g = "{:g}".format(float(gm.split("/")[0])); w = O + f"waves/w{g}.txt"
        if not os.path.exists(w): subprocess.run([O + "gaowave", g, "10", "10", w], check=True, env={**os.environ, "CPD0": "50"})   # the chord as it reaches Clip at this Gain
        env = {**os.environ, "JOIN": "none", "CPD0": "50", "LADDER": LAD, "MAPDIR": D(gm)[len(O):], "WAVEFILE": w, "MASTER": gm.split("/")[1], "OMP_NUM_THREADS": "1", "STRIDE": "2"}; env.pop("SPLIT", None); subprocess.run([PY, "-c", RD, str(p)], cwd=O, env=env, check=True, stdout=subprocess.DEVNULL)
    print("done"); sys.exit()
T = {}
for gm in LIST:
    for p in PAIRS:
        if have(gm, p):
            f = FULL(gm, p) if os.path.exists(FULL(gm, p)) else D(gm) + f"{p}a.f32"; w = np.fromfile(f, np.float32).reshape(2, 11, 4, 873, 2)[..., 0]; i = np.unravel_index(w.argmax(), w.shape); T[gm, p] = (float(w.max()), f"{('up', 'down')[i[0]]} {N[i[1]]} contact {i[2] + 1} start {i[3]}" + (" (all moments)" if f == FULL(gm, p) else ""))
        elif key(gm, p) in OLD: T[gm, p] = OLD[key(gm, p)]
print("Gain/Master " + " ".join(f"{p}-{p + 1:<4d}" for p in PAIRS)); [print(f"{gm:11s} " + " ".join(f"{T[gm, p][0]:.3f}{'*' if T[gm, p][0] > .884 else ' '}" if (gm, p) in T else "  -   " for p in PAIRS)) for gm in LIST]
for p in PAIRS:
    q = [(T[gm, p], gm) for gm in LIST if (gm, p) in T]
    if q: b = max(q); print(f"{p}-{p + 1}: highest {b[0][0]:.3f} at {b[1]}, {b[0][1]}; {len(q)} of {len(LIST)} settings read")
