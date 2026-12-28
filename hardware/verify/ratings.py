"""Every part's stress at 132 V mains against its rating (SPDX-License-Identifier: AGPL-3.0-or-later), 2026-12-23, the family's rule before a lock: list each diode,
capacitor, transistor and regulator above 80 % of its voltage rating and each resistor above 60 % of its power rating, then cure or justify it.
The registered power deck from cold, mains x 1.1, and x 1.06 more on the secondary: the netlist takes the transformer's 20 VAC as its open-circuit voltage and a
toroid of this size rises a few percent unloaded (Antek gives no figure: 6 % assumed). Three cases: no load, no signal; a 220 Hz sine clipped at every stage (all
knobs 10) into 6.4 ohm at Sag 0 (the most into the load) and at Sag 10 (the droop amplifiers at their most). Voltages: the largest over the whole run, power-on included, from
the simulator's output 64000 times a second. Powers: the mean over the last 0.3 s, as if held for ever.
    ratings.py run | report"""
import json, os, re, sys, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE)); sys.path[:0] = [os.path.join(ROOT, "tools"), HERE, os.path.dirname(HERE)]
import tran, slot, design as D, netlist as N, power as PW
OUT = os.path.join(ROOT, "work", "ratings"); SR = 16000; OS = 4; T = 2.2; MAINS = 1.1 * 1.06
ALL = dict(gain=10, treble=10, bass=10, master=10, clip=0, shade=0, reverb=0); CASES = {"idle": (dict(sag=3), 0.0), "sag0": (dict(ALL, sag=0), 0.5), "sag10": (dict(ALL, sag=10), 0.5)}
# volts: semiconductors by model, capacitors by the parts list (README); a part whose rating the list does not state is marked "?" and taken at the least common one
VD = {"D1N4007": 1000, "D1N4148": 75, "BAV199": 70, "BAV99": 70, "TLHR5400": 6, "DBAV21": 200}; BRIDGE = 200
VQ = {"J201": 40, "BC846B": 65, "BC856B": 65}
VC = {"CRESP": 50, "CRESN": 50, "CLOCP": 50, "CLOCN": 50, "CJTP": 50, "CJTAP": 100, "CLDO": 100, "CJF": 35, "CGTOP": 25, "CMTOP": 25, "CS2B": 63, "CS1AGC": 25, "CS1GC": 25, "CPD0": 50, "CGA": 25, "CS1DBC": 63,
      "CBPT": 63, "CMXD": 63, "CMXR": 63, "CT3": 25, "CT4": 25, "CM8N": 50, "CM8D": 50, "CPDF": 50, "CREF": "25?", "CS1B": "25?", "CQ2K": "25?", "CPG": 50, "CZ": "63?", "CB1": "63?", "CRV": "63?", "CPDL": 63, "CHD": 63, "CSM": 50}
W = {"RLED": 1.0, "RSNS": 10.0, "RZ": 3.0, "ROUT": 5.0}; W0 = 0.25
MODEL_ONLY = re.compile(r"^(RWA|RWB|RLH\d|RLDO|RGW|RPU|RPE|RGV|RGT|RTKI|RTKO|RLDC|RSRE|RS3[AB]|CLH\d|CPU|CGT|CCBL|RM8)$")   # windings, the guitar, the tank, the coil, model elements
def deck(kn, load=6.4, **k): return PW.build(kn, mains=MAINS, load=load, smooth=True, envelope="0 0 0.025 0 0.026 1", **k)
def parts(txt):
    """(kind, name, node a, node b, value or model) of every top-level part"""
    o = []; sub = False
    for l in txt.splitlines():
        s = l.split()
        if l.lower().startswith(".subckt"): sub = True
        if not sub and s and s[0][0] in "RCDQJX" and not MODEL_ONLY.match(s[0]): o.append(s)
        if l.lower().startswith(".ends"): sub = False
    return o
def num(x):
    m = re.match(r"([-\d.]+(?:e[-+]?\d+)?)([a-zA-Z]*)$", x, re.I); return float(m[1]) * {"": 1, "k": 1e3, "meg": 1e6, "m": 1e-3, "u": 1e-6, "n": 1e-9, "p": 1e-12}[m[2].lower()]
def pairs(p):
    """what to look at: [(name, kind, + node, - node, rating, note)]"""
    o = []
    for s in p:
        n, k = s[0], s[0][0]
        if k == "R": o.append((n, "R", s[1], s[2], num(s[3]), ""))
        elif k == "C": v = VC.get(n, "50?"); q = str(v).endswith("?"); o.append((n, "C", s[1], s[2], float(str(v).rstrip("?")), "not stated" if q else ""))
        elif k == "D" and s[3] in VD: o.append((n, "D", s[2], s[1], BRIDGE if n.startswith("DB") else VD[s[3]], s[3]))       # reverse: cathode over anode
        elif k == "J" or s[-1].startswith("J201MX"): o += [(n, "Q", s[1], s[2], VQ["J201"], "drain-gate"), (n, "Q", s[3], s[2], VQ["J201"], "source-gate")]
        elif k == "Q": o += [(n, "Q", s[1], s[3], VQ[s[4]], "C-E " + s[4]), (n, "Q", s[1], s[2], VQ[s[4]], "C-B " + s[4])]
        elif s[-1] == "LM3886P": o.append((n, "Q", s[4], s[5], 84, "V+ to V- (84 V with signal)"))
        elif s[-1] == "SPKSW": o.append((n, "Q", s[3], s[4], 100, "across the switch (IRLB4030 VDSS)"))
    return o + [("LM317", "Q", "vpr", "vp15", 40, "in to out"), ("LM337", "Q", "vn15", "vnr", 40, "in to out"), ("LT3014B", "Q", "vjr", "0", 80, "in")]
def run():
    os.makedirs(OUT, exist_ok=True)
    for nm, (kn, amp) in CASES.items():
        fn = f"{OUT}/{nm}.json"
        if os.path.exists(fn) and json.load(open(fn))["src"] == N.src_hash(): continue
        P = pairs(parts(deck(kn))); nodes = sorted({x for q in P for x in q[2:4]} - {"0"}); t = np.arange(int(T * SR)) / SR; x = amp * np.sin(2 * np.pi * 220 * t) * np.clip((t - 1.0) / 0.05, 0, 1)
        bk = dict(envelope="0 0 0.025 0 0.026 1", mains=MAINS, load=6.4, smooth=True, mute_ic=-16.7 if amp else None, mute_settle=(-16.7, 9.0) if amp else None)   # playing: the mute held open; it takes 3 s after power-on, and until 2026-12-24 these runs were muted without anyone noticing
        with slot.spice_slot(2): r = tran.run_segment(x, kn, sr=SR, os_rate=OS, probes=("po", "sk"), tag="rat", build=PW.build, build_kw=bk, solver="robust", keep=True, tmax_us=4.0, save_extra=[f"v({n})" for n in nodes], post="write all.raw\n", points="solver")
        a, names = raw(os.path.join(r["_dir"], "all.raw")); tt = a[:, 0]; V = lambda n: 0.0 if n == "0" else a[:, names[f"v({n})".lower()]]; w = tt > T - 0.3; res = []
        for (n, k, p, q, v, note) in P:
            d = V(p) - V(q); res.append([n, k, float(np.trapezoid(d[w] ** 2, tt[w]) / np.ptp(tt[w]) / v) if k == "R" else float(np.max(np.abs(d)) if k in "CQ" else np.max(d)), v, note, float(tt[np.argmax(np.abs(d) if k in "CQR" else d)])])
        y = a[w][:, names["v(po)"]] - a[w][:, names["v(sk)"]]; rms = float(np.sqrt(np.trapezoid(y ** 2, tt[w]) / np.ptp(tt[w])))
        if kn.get("sag") == 0 and amp and rms < 8: sys.exit(f"ratings: STOP, {nm}: only {rms:.1f} V rms at the speaker, the amp is not playing")
        json.dump(dict(src=N.src_hash(), stamp=r["_stamp"], secs=r["_secs"], rows=res, rms=rms), open(fn, "w")); print("kept", nm, round(r["_secs"]), "s", r["_stamp"], flush=True)
        import shutil; shutil.rmtree(r["_dir"], ignore_errors=True)
def raw(fn):
    b = open(fn, "rb").read(); i = b.index(b"Binary:\n") + 8; h = b[:i].decode(); nv = int(re.search(r"No. Variables: *(\d+)", h)[1]); np_ = int(re.search(r"No. Points: *(\d+)", h)[1])
    v = re.search(r"Variables:\n(.*?)Binary:", h, re.S)[1].split("\n"); return np.frombuffer(b, np.float64, nv * np_, i).reshape(np_, nv), {l.split()[1].lower(): int(l.split()[0]) for l in v if l.strip()}
def report():
    J = {n: json.load(open(f"{OUT}/{n}.json")) for n in CASES if os.path.exists(f"{OUT}/{n}.json")}; best = {}
    for c, j in J.items():
        for n, k, x, v, note, t in j["rows"]:
            if n in ("RSAGP", "RSAGN"): continue   # wires
            lim = W.get(n, W0) if k == "R" else v; u = x / lim
            if (n, note) not in best or u > best[n, note][0]: best[n, note] = (u, k, x, lim, c, t)
    bad = sorted(((u, n, *r) for (n, note), (u, *r) in best.items() for r in [r + [note]] if u > (0.6 if r[0] == "R" else 0.8)), reverse=True)
    print("speaker rms " + ", ".join(f"{c} {j['rms']:.1f} V" for c, j in J.items()))
    for u, n, k, x, lim, c, t, note in bad: print(f"   {n:7s} {x:7.3f} {'W of' if k == 'R' else 'V of'} {lim:.3g}  {100 * u:4.0f} %  {c} at {t:.3f} s  {note}")
    near = sorted(((r[0], n, note) for (n, note), r in best.items()), reverse=True)[len(bad):len(bad) + 12]; print("   next: " + ", ".join(f"{n} {100 * u:.0f} %" for u, n, _ in near))
    ns = sorted({n for (n, note) in best if note == "not stated"}); print("   ratings the parts list does not state:", " ".join(ns))
    print(f"ratings: {len(bad)} of {len(best)} above the line ({len(J)} of {len(CASES)} cases)   " + " | ".join(sorted({j['stamp'] for j in J.values()})))
if __name__ == "__main__": {"run": run, "report": report}[sys.argv[1]]()
