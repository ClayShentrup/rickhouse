"""phongrid.py: phon (~/amp-coord/phonfast.py) over the suite's whole tone grid (89 settings) x CLIP at both outputs, 50 uF; renders in batches in phon/g/, deleted once read; the readings and the dB levels stay in phon/grid.json, grid_db.json. Can be stopped and started again.   phongrid.py read: rows over .7, the worst ones
The picks (COMMON.md 334, 335): the family's 28 (phon/vpicks.py, a copy of UH-20's: 16 real, 12 synthetic), each recording's own level -12 to +12 dB, peaks in volts at the jack. TURN=1: all of them with the guitar's polarity turned, only the rows named in ONLY (a list of render names), its own files.
phongrid.py chosen: writes phon/turn<TAG>.json, the ten worst settings and ten spread evenly over the rest; phongrid.py pairs: turned against recorded"""
import sys, os, json, subprocess, shutil, numpy as np; H = os.path.expanduser("~/"); P = H + "rickhouse-eng-work/phon/"; UF = os.environ.get("UF", ""); TAG = os.environ.get("TAG", UF); G = P + f"g{TAG}" + ("_turned" if os.environ.get("TURN") == "1" else "") + "/"; f = lambda v: np.maximum.accumulate(v) - np.array(v); TURN = "_turned" if os.environ.get("TURN") == "1" else ""; J = P + f"grid{TAG}{TURN}.json"; JD = P + f"grid_db{TAG}{TURN}.json"; PF = P + "pos28.json"; VF = P + "volts28.json"
load = lambda p: json.load(open(p)) if os.path.exists(p) else {}
SH = os.environ.get('SHARD', ''); part = lambda p, i: p[:-5] + f'_s{i}.json'; both = lambda p: {**load(p), **load(part(p, 0)), **load(part(p, 1))}   # SHARD=0 or 1: half of the list, files of its own; every reading mode takes them together
worst = lambda d: max(float(f(v).max()) for w in d.values() for v in w)
if "chosen" in sys.argv:   # a setting = every knob, Clip included; both its outputs run turned
    D = both(J); S_ = {}; [S_.setdefault(n.rsplit("_", 1)[0], []).append(worst(d)) for n, d in D.items()]; o = sorted(S_, key=lambda k: -max(S_[k])); rest = sorted(o[10:]); ev = [rest[int((i + .5) * len(rest) / 10)] for i in range(10)]
    json.dump([n for n in D if n.rsplit("_", 1)[0] in o[:10] + ev], open(P + f"turn{TAG}.json", "w")); print("ten worst:", *[f"{k} {max(S_[k]):.2f}" for k in o[:10]], "ten spread evenly:", *[f"{k} {max(S_[k]):.2f}" for k in ev], sep="\n  "); sys.exit()
if "pairs" in sys.argv:
    D, T = both(P + f"grid{TAG}.json"), both(P + f"grid{TAG}_turned.json"); bad = 0; assert T and all(n in D for n in T)
    for n in T:   # pick by pick and window by window, and the row's own worst
        d = max(((float(f(T[n][k][i]).max()) - float(f(D[n][k][i]).max()), k, i) for k in T[n] for i in range(3))); a, b = worst(D[n]), worst(T[n]); x = b > .7 >= a or d[0] > .15; bad += x; print(f"{'OVER' if x else 'ok  '} {n}: recorded {a:.2f}, turned {b:.2f} phon; most a pick loses by turning {d[0]:+.2f} ({d[1]}, window {d[2] + 1})")
    print(f"turned polarity: {bad} of {len(T)} rows over .7 where their pair isn't, or more than .15 worse: {'THE WHOLE GRID RUNS TURNED' if bad else 'the recorded polarity stands'}"); sys.exit()
if "read" in sys.argv:
    D, B = both(J), both(JD); VV = load(VF); W = ("first 20 ms", "20 to 100 ms", "held"); r = []
    for nm, d in D.items():
        for k, w in d.items(): spl, pick = k.split("|"); r += [(float(f(v).max()), VV[pick.strip()][int(f(v).argmax())], nm, spl, pick, W[i], float(f(B[nm][pick][i]).max())) for i, v in enumerate(w)]
    r.sort(reverse=True); over = [q for q in r if q[0] > .7]; print(f"{len(D)} renders, {len(r)} readings, {len(over)} over .7 phon in {len({q[2] for q in over})} renders")
    for q in (over or r)[:60] if over else r[:12]: print(f"{q[0]:.2f} phon ({q[6]:.2f} dB) at {q[1]:.2f} V peak | {q[2]} | {q[4]}, {q[5]}, {q[3]} dB SPL")
    sys.exit()
sys.dont_write_bytecode = True; sys.path.insert(0, H + "rickhouse-eng-work/suite-frozen3"); import amp_sanity as A, soundfile as sf; os.chdir(H + "rickhouse-eng"); s = json.load(open(H + "rickhouse-eng-work/engnew/" + os.environ.get("SPEC", "spec_try.json"))); amp = A.Amp(s, H + "rickhouse-eng-work/block/" + os.environ.get("BIN", "rickhouse_T2" + (f"_{UF}" if UF else ""))); os.makedirs(G, exist_ok=True); sys.path.insert(0, P); import vpicks as VP
SR = 48000; BK = __import__("hashlib").sha256(open(VP.__file__, "rb").read()).hexdigest(); assert BK.startswith("4f47b8b5c12c"), "phon/vpicks.py is not the family's bank"; x, pos, V = VP.bank(); x = np.asarray(x, float) * (-1 if TURN else 1); pos = {k: [[int(q), int(L)] for q, L in v] for k, v in pos.items()}; V = {k: [float(q) for q in v] for k, v in V.items()}
for file, d in ((PF, pos), (VF, V)):
    if os.path.exists(file): assert load(file) == d, file
    else: json.dump(d, open(file, "w"))
assert len(pos) == 28; print(f"28 picks, {len(x) / SR:.0f} s, tops {min(v[-1] for v in V.values()):.2f} to {max(v[-1] for v in V.values()):.2f} V peak at the jack (full scale 1.6 V){', POLARITY TURNED' if TURN else ''}", flush=True)
fx = {k: 0 for k in s.get("fx_knobs", [])}; todo = []
def room():
    """the cap is two processes in all: wait while the self-test (pid in HOLD) keeps two workers of its own busy"""
    import time
    while (h := os.environ.get("HOLD")) and sum(1 for q in subprocess.run(["ps", "-axo", "ppid=,stat="], capture_output=True, text=True).stdout.splitlines() if q.split()[0] == h and q.split()[1][0] == "R") >= 2: time.sleep(3)
name = lambda kn, on: "_".join(f"{k}{kn[k]:g}" for k in ("clip", "gain", "master", "treble", "bass", "shade")) + "_" + on
for clip in map(float, os.environ.get("CLIP", "0 5 10").split()):
    for kn in A.nq_tone_grid(amp, False): todo += [({**fx, **kn, "clip": clip, **o[1]}, o[0].split()[-1], o[2]) for o in A.nq_outputs(amp)]
if "TREBLE" in os.environ:   # the Treble pot's top: the hot settings at these places on today's law, Clip 0
    todo = [({**fx, "sag": 0, "clip": 0.0, "gain": 10.0, "master": 10.0, "treble": tr, "bass": b, "shade": sh, **o[1]}, o[0].split()[-1], o[2]) for tr in map(float, os.environ["TREBLE"].split()) for sh in (10.0, 5.0, 0.0) for b in (10.0, 0.0, 5.0) for o in A.nq_outputs(amp)]
if (top := float(os.environ.get("TOP", 10))) != 10: [k.update(treble=top) for k, _, _ in todo if k["treble"] == 10]   # Treble's top on today's law
if "ENDS" in os.environ: todo = [t for t in todo if t[0]["treble"] in (0, 10) and t[0]["bass"] in (0, 10)]   # the pots' ends: they do not hang on the laws
if "M5" in os.environ: [k.update(master=float(os.environ["M5"])) for k, _, _ in todo if k["master"] == 5]   # Master 5 of the grid at the amp's own default
first = lambda k: 0 if k["gain"] == k["master"] == 10 and k["treble"] > 8 else 1 if k["gain"] == k["master"] == 10 else 2   # the search's worst rows and their neighbors, the other hot corners, the rest
todo.sort(key=lambda t: (first(t[0]), t[0]["clip"])); done = both(J); only = set(load(P + f'turn{TAG}.json')) if TURN and os.environ.get('ONLY') else None; todo = [t for t in todo if only is None or name(t[0], t[1]) in only]; todo = [t for t in todo if name(t[0], t[1]) not in done]; todo = todo[int(SH)::2] if SH else todo; J, JD = (part(J, SH), part(JD, SH)) if SH else (J, JD); G = G[:-1] + f'_s{SH}/' if SH else G; os.makedirs(G, exist_ok=True); todo = todo[:int(os.environ.get('MAX', 10**6))]; EARLY = int(os.environ.get('EARLY', 32)); print(len(todo), "renders to do", flush=True)
for i in range(0, len(todo), 8):
    b = todo[i:i + 8]; B = load(JD); fs = []
    for kn, on, cab in b:
        room(); y = np.asarray(amp.render(x, kn, cab=cab), float); nm = name(kn, on); assert np.isfinite(y).all(), nm; sf.write(G + nm + ".wav", y, SR, subtype="FLOAT"); fs.append(G + nm + ".wav")
        B[nm] = {k: [[10 * float(np.log10(np.mean(y[q + int(u * SR):q + min(L, int(v * SR))] ** 2) + 1e-20)) for q, L in p] for u, v in ((0, .02), (.02, .1), (.1, 9))] for k, p in pos.items()}
    json.dump(B, open(JD + "n", "w")); os.replace(JD + "n", JD); room(); subprocess.run([H + "hanwell-work/harder/iso/v/bin/python", H + "amp-coord/phonfast.py", J, *fs], check=True, env={**os.environ, "POS": PF}, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL); [os.remove(q) for q in fs]
    D = load(J); assert all(name(k, o) in D for k, o, _ in b); w = max((float(f(v).max()), nm) for nm in (name(k, o) for k, o, _ in b) for q in D[nm].values() for v in q); print(f"{i + len(b)} of {len(todo)}: worst of this batch {w[0]:.2f} phon, {w[1]}{'  FAIL over .7' if w[0] > .7 else ''}", flush=True)
    if i + len(b) >= EARLY > i and (o := [n for n, d in D.items() if worst(d) > .7]): print(f"STOPPED after the first {i + len(b)} of this half: {len(o)} rows over .7 phon:", *[f"{n} {worst(D[n]):.2f}" for n in o], sep="\n  "); shutil.rmtree(amp.tmp, ignore_errors=True); sys.exit(3)
shutil.rmtree(amp.tmp, ignore_errors=True); print("done")
