"""Every J2 row on a tree's own netlist (no study edits): j2rows.py TREE [rows: same bias hiss rails top loop ramp]. Today's figures from the same tree with RH_Q2TRIM=before, which 'same' compares with the deck of the last commit."""
import json, os, re, subprocess, sys
T = os.path.expanduser(sys.argv[1]); ROWS = sys.argv[2:] or "same hiss rails top loop ramp bias".split(); sys.path[:0] = [T + "/hardware/verify", T + "/tools"]; ME = os.path.abspath(__file__)
if os.environ.get("J2DECK"):
    from spice import N; print("DECK" + json.dumps([N.build(dict(k), source="jack", supply="dc") for k in json.loads(os.environ["J2DECK"])])); sys.exit()
import numpy as np, stages as ST, noise as NO
from spice import run, wr, N, D
S = [("defaults", {}), ("G10 M10", dict(gain=10, master=10)), ("G10 M10 T10 B0", dict(gain=10, master=10, treble=10, bass=0))]
S0 = [dict(k, sag=0, reverb=0) for _, k in (S[0], S[2])]
def decks(tree, before):
    e = dict(os.environ, J2DECK=json.dumps(S0 + [S[2][1]])); e.pop("RH_Q2TRIM", None)
    if before: e["RH_Q2TRIM"] = "before"
    return json.loads(next(l for l in subprocess.run([sys.executable, ME, tree], env=e, capture_output=True, text=True).stdout.splitlines() if l.startswith("DECK"))[4:])
print(f"J2ROWS tree {sys.argv[1]} netlist {N.src_hash()}", flush=True)
old = decks(T, True) if set(ROWS) & {"same", "top", "rails"} else None
if "same" in ROWS:
    a = decks(os.path.expanduser(os.environ.get("J2OLD", "SET_J2OLD")), False); norm = lambda t: re.sub(r"(?m)^(\*.*|\.include.*)$", "", t); print("SAME: the tree's RH_Q2TRIM=before is the last commit's deck, element for element:", [norm(x) == norm(y) for x, y in zip(a, old)], flush=True)
if "hiss" in ROWS:
    o = []
    for nm, kn in S: f, q = NO.parts(kn); fl, aw = NO.total(f, q); o.append(f"{nm} {20 * np.log10(aw):.2f} dBV(A)")
    print("HISS " + "; ".join(o), flush=True)
def rail(t, l, ac, probe="vm(po,sk)"):
    t = t.replace("VJACK jk 0 DC 0 AC 1", "VJACK jk 0 DC 0"); assert " AC 1" not in t and t.count(l) == 1, l
    d, _ = run(t.replace(l, ac) + ".ac dec 40 1 20k\n.control\nrun\nwrdata @D@/r.txt " + probe + "\n.endc\n.end\n", "j2r"); return wr(d + "/r.txt", 1)
if "rails" in ROWS:
    new = N.build(S[2][1], source="jack", supply="dc")
    for nm, t in (("now", new), ("before", old[2])):
        for r, l in (("+15 V", "VP15 vp15 0 15.0"), ("-15 V", "VN15 vn15 0 -15.0"), ("+22 V", "VJ vj 0 22.0")):
            f, (y,) = rail(t, l, l + " AC 1"); print(f"RAIL {nm} {r} to the speaker, V per V at 60/100/120/1k Hz, {S[2][0]}: " + " ".join(f"{np.interp(h, f, y):.3f}" for h in (60, 100, 120, 1000)), flush=True)
    f, (y,) = rail(new, "XQ2R q2rf 0 LM4040_10", "XQ2R q2rf q2rz LM4040_10\nVQ2RZ q2rz 0 DC 0 AC 1"); en = 180e-6 / 1e4 ** .5; k = f >= 20; print(f"REF its own noise alone at the speaker, {S[2][0]}: {10 * np.log10(np.trapezoid((y[k] * en) ** 2 * 10 ** (NO.aweight_db(f[k]) / 10), f[k])):.1f} dBV(A); V per V at 100 Hz {np.interp(100, f, y):.3f}", flush=True)
    t = new.replace("VJACK jk 0 DC 0 AC 1", "VJACK jk 0 DC 0"); d, _ = run(t + "IZ 0 s2b DC 0 AC 1\n.ac dec 20 1 20k\n.control\nrun\nwrdata @D@/z.txt vm(s2b)\n.endc\n.end\n", "j2z"); f, (z,) = wr(d + "/z.txt", 1); print("ZS2B ohm: " + " ".join(f"{h}:{np.interp(h, f, z):.0f}" for h in (20, 100, 1000)), flush=True)
if "top" in ROWS:
    F = (5, 20, 41, 82, 200, 500, 1000, 2000, 5000, 10000, 20000)
    for nm, k, a in zip(("defaults", "G10 M10 T10 B0"), S0, old):
        y = []
        for t in (a, N.build(k, source="jack", supply="dc")): d, _ = run(t + ".ac dec 40 4 40k\n.control\nrun\nwrdata @D@/r.txt vm(po,sk)\n.endc\n.end\n", "j2t"); f, (q,) = wr(d + "/r.txt", 1); y.append(np.interp(np.log(F), np.log(f), 20 * np.log10(q)))
        e = y[1] - y[0]; print(f"TOP {nm}: 1 kHz {e[6]:+.3f} dB against before; the rest re 1 kHz: " + " ".join(f"{h}:{z - e[6]:+.3f}" for h, z in zip(F, e)), flush=True)
if "loop" in ROWS:
    sys.argv = sys.argv[:1]; import stageloop as SL; q = SL.least({}, only=["Q2C"])[0]; print(f"LOOP {q[4]:.1f} degrees at {q[5] / 1e6:.2f} MHz", flush=True)
if "ramp" in ROWS:
    KEEP = re.compile(r"^(VP15|VN15|VJ|XJQ2|RD2|RS2\w|CS2B|DQ2K|RQ2\w|CQ2\w|RTQ2\w|CTQ2|XQ2\w|CST|RSTT|\.include|\.lib|\.model|\.option|\.temp)\b", re.I); rl = lambda v: f" PWL(0 0 .05 0 .15 {v} 8.15 {v} 8.25 0 9 0)"
    for nm, t in (("now", N.build(S[2][1], source="jack", supply="dc")), ("before", (old or decks(T, True))[2])):
        L = [l for l in t.splitlines() if KEEP.match(l)]; L = [" ".join(l.split()[:3]) + rl(l.split()[3]) if l.split()[0] in ("VP15", "VN15", "VJ") else l for l in L]; d, _ = run("* J2 alone\n" + "\n".join(L) + "\nRCPB cpi 0 29.4k\nRG2G g2 0 100\n.tran 1m 9 0 1m uic\n.control\nrun\nwrdata @D@/r.txt v(d2) v(s2b) v(cpi)\n.endc\n.end\n", "j2p"); x, y = wr(d + "/r.txt", 3); g = np.arange(0, 9, 1e-3); y = [np.interp(g, x, q) for q in y]; b = np.where(np.abs(y[0] - y[0][8100])[:8100] > .1)[0]
        print(f"RAMP {nm}: drain ends at {y[0][8100]:.2f} V, within .1 V {1e3 * (g[b[-1]] - .15):.0f} ms after the rails; Clip's input {y[2].min():+.3f}..{y[2].max():+.3f} V over on and off", flush=True)
if "bias" in ROWS:
    print("UNSET " + ", ".join(f"{p} {ST.near(p, D.Q2_TRIM['pos'], {})[1]:.2f}" for p in ST.PARTS) + " V: every part with the typical part's setting", flush=True)
    print(subprocess.run([sys.executable, T + "/hardware/verify/q2rest.py"], capture_output=True, text=True).stdout)
print("J2ROWS DONE")
