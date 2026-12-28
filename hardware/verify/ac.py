"""Small-signal responses (SPDX-License-Identifier: AGPL-3.0-or-later): EMF (or jack) to chosen nodes, as complex numbers. Until 2026-12-26 this was ac() and gave dB and ngspice's vp(), which is in radians, and two tools read it as degrees: nobody gets a bare phase any more. db() for the level in dB."""
import sys, json, numpy as np
from spice import run, wr, N, D
def response(kn, nodes, source="pickup", f0=10, f1=40e3, ppd=24, extra=""):
    txt = N.build(kn, source=source, supply="dc") + extra
    vec = " ".join(f"vr({n}) vi({n})" for n in nodes)
    txt += f".ac dec {ppd} {f0} {f1}\n.control\nrun\nwrdata @D@/ac.txt {vec}\n.endc\n.end\n"
    d, out = run(txt, "ac")
    try: f, ys = wr(d + "/ac.txt", 2 * len(nodes))
    except Exception: print(out[-3000:]); raise
    return f, {n: ys[2 * k] + 1j * ys[2 * k + 1] for k, n in enumerate(nodes)}
def ac(*a, **k): raise TypeError("ac.ac() is gone: ac.response() gives complex numbers (an old caller would take the first two frequencies for dB and phase, without an error)")
def db(h): return 20 * np.log10(np.abs(h))
FR = [50, 100, 200, 400, 800, 1600, 3200, 6400, 12800]
def show(f, r, label=""):
    for n, h in r.items():
        print(f"{label}{n:6s} " + " ".join(f"{np.interp(x, f, db(h)):6.1f}" for x in FR))
if __name__ == "__main__":
    kn = json.loads(sys.argv[1]) if len(sys.argv) > 1 else {}
    nodes = sys.argv[2].split(",") if len(sys.argv) > 2 else ["jk", "d1", "tw", "vw", "d2", "cp", "cja", "cla", "cw", "so", "mx", "po"]
    f, r = response(kn, nodes)
    print("node   " + " ".join(f"{x:>6g}" for x in FR)); show(f, r)
