"""Lost contacts and a forgotten trimmer in J2's bias, on the tree's own netlist: 196 Hz, .16 V peak = 0 dB, steps 0 / +6 / +12 dB, stiff supply. flt2.py TREE run|report"""
import os, sys, re, subprocess
T = os.path.expanduser(sys.argv[1]); BEF = os.environ.get("RH_Q2TRIM") == "before"; sys.path[:0] = [T + "/hardware/verify", T + "/tools"]
import numpy as np, tran, stages as ST, q2bias as B
from spice import N, D
SR = 48000; O = T + "/work/flt/"; os.makedirs(O, exist_ok=True); P0 = D.Q2_TRIM["pos"]; HI, LO, MID = "bin b1.66 Vp1.15", "bin b0.92 Vp0.30", "sheet b1.66 I0.2"
OP = lambda n: (rf"^({n} \S+ \S+) \S+$", r"\1 1e9"); PK = ("card", HI, "sheet b0.92 I1.0", MID, LO)
C = {"before": (P0, "card", [])} if BEF else {"set": (P0, "card", []), **{f"forgotten at mid travel, {p}": (.5, p, []) for p in PK}, **{f"wiper open, {p}": (P0, p, [OP("RTQ2W")]) for p in PK},
     "reference open": (P0, "card", [(r"^XQ2R .*$", "* open")]), "reference short, or its feed open": (P0, "card", [(r"^XQ2R q2rf 0 .*$", "RQ2S q2rf 0 0.01")]), "54.9k open": (P0, "card", [OP("RTQ2F")]), "20k open": (P0, "card", [OP("RTQ2V")]), "pot open at ground": (P0, "card", [OP("RTQ2A")]), "pot open at the reference": (P0, "card", [OP("RTQ2B")]),
     "diode open": (P0, "card", [(r"^DQ2K .*$", "* open")]), "diode short": (P0, "card", [(r"^DQ2K .*$", "RQ2S 0 q2k 0.01")]), "15k open": (P0, "card", [OP("RQ2K")]), "6.04k open": (P0, "card", [OP("RS2B")]), "150 ohm or the follower's output open": (P0, "card", [OP("RS2F")]), "CS2B open": (P0, "card", [(r"^CS2B .*$", "* open")])}
G3 = ("before", "set", "forgotten", "wiper open", "reference open", "150")
env = np.r_[np.zeros(int(.15 * SR)), np.repeat([1, 2, 4.0], int(.3 * SR))]; t = np.arange(len(env)) / SR; x = .16 * np.convolve(env, np.ones(240) / 240, "same") * np.sin(2 * np.pi * 196 * t)
def fn(kn, nm): return O + re.sub(r"\W+", "_", kn + " " + nm) + ".npz"
def go(kn, K, nm, c):
    if os.path.exists(fn(kn, nm)): return
    def ed(t):
        for a, b in c[2]: t, n = re.subn("(?m)" + a, b, t); assert n == 1, (nm, a, n)
        return t
    b, vp = ST.PARTS[c[1]]; j = {"Q2": dict(beta=b, vp=vp, trim=c[0])}
    try: r = tran.run_segment(x, K, probes=("po", "sk", "d2", "s2b", "g2", "g2o"), supply="dc", source="jack", tag="j2f", os_rate=2, edit=ed, level=False, build_kw=dict(jfets=j, temp=25))
    except Exception as e: print("NO", kn, nm, str(e)[:200], flush=True); return
    np.savez(fn(kn, nm), src=N.src_hash(), y=r["po"] - r["sk"], **{k: r[k] for k in ("d2", "s2b", "g2", "g2o")}, secs=r["_secs"]); rep(kn, nm)
def rep(kn, nm):
    h = []
    for z in (np.load(fn(kn, "before")), np.load(fn(kn, nm))): n = int(.18 * SR); h.append([B.hk(z["y"][int((.15 + (k + 1) * .3) * SR) - n - 240:][:n]) for k in range(3)])
    rest = [z[k][int(.05 * SR):int(.14 * SR)].mean() for k in ("d2", "s2b")]; a, b = h; ig = 1e3 * np.abs(z["g2o"] - z["g2"]).max() / 100
    print(f"FLT {kn} {nm:46s} rest d2 {rest[0]:6.2f} s2b {rest[1]:+6.2f}; against before {' '.join(f'{q[0] - p[0]:+6.2f}' for p, q in zip(a, b))} dB; H2 {' '.join(f'{q[1]:6.1f}' for q in b)}; H3 {' '.join(f'{q[2]:6.1f}' for q in b)}; gate current {ig:.2f} mA; s2b {z['s2b'].min():+.2f}..{z['s2b'].max():+.2f}; {float(z['secs']):.0f} s {z['src']}", flush=True)
if __name__ == "__main__":
    KS = (("G10", dict(gain=10.0, sag=0.0, shade=0.0, reverb=0.0)), ("G3", dict(gain=3.0, sag=0.0, shade=0.0, reverb=0.0)))
    if sys.argv[2] == "run" and not BEF: subprocess.run([sys.executable, *sys.argv], env=dict(os.environ, RH_Q2TRIM="before"), check=True)
    for kn, K in KS:
        for nm, c in C.items():
            if kn == "G3" and not nm.startswith(G3): continue
            go(kn, K, nm, c) if sys.argv[2] == "run" else rep(kn, nm)
    if not BEF: print("FLT DONE")
