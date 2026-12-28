"""(2026-12-15, the design review's rule after the switch-on stall) the op-amp macros' own self-check: with each macro as a unity follower
into 10k, its supplies swept from 0 to full span (symmetric, 0.5 V steps) and at every span the input swept across the full range,
the output must be monotone (non-decreasing) in the input and the DC solution must exist. This is the property the old output-limit
form broke: below dhi + dlo of span its limits crossed, the output fell as the input rose between them, and ngspice's timestep
collapsed at every switch-on and switch-off. Covers spice/models.lib's OPA2134, OPA2140, OPA1655 and LM3886, and spice/power.py's
LM3886P (its mute input held on).
    models_check.py [models.lib]        exit 1 on any failure"""
import os, re, subprocess, sys, tempfile, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(HERE)), "tools"))
import ngcheck
LIB = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(HERE), "spice", "models.lib")
PARTS = (("OPA2134", 30.0), ("OPA2140", 30.0), ("OPA1655", 30.0), ("LM3886", 70.0), ("LM3886_IQMAX", 70.0), ("LM3886P", 70.0))
def lm3886p():
    src = open(os.path.join(os.path.dirname(HERE), "spice", "power.py")).read()
    t = re.search(r'LM3886P = """(.*?)"""', src, re.S).group(1)
    # (2026-12-17) its quiescent current is the LIB's LM3886 card's (power_cycle.lm3886p() substitutes it the same way)
    card = re.search(r"^\.subckt LM3886 inp inn out vcc vee\n(.*?)^\.ends", open(LIB).read(), re.S | re.M).group(1)
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); import netlist as _N
    return t.replace("@IQ@", re.search(r"\biq=(\S+)", card).group(1)).replace("@Q@", _N.pa_qline("LM3886"))
def check(part, full):
    inst = f"X1 a o o vp vn {part}" if part != "LM3886P" else "VU u 0 1\nX1 a o o vp vn u LM3886P"
    extra = lm3886p() if part == "LM3886P" else ""
    cir = (f"* {part}: follower, supplies and input swept\n.include {LIB}\n{extra}\nVS s 0 0\nEP vp 0 s 0 0.5\nEN vn 0 s 0 -0.5\nVI a 0 0\n{inst}\nRL o 0 10k\n"
           f".options gmin=1e-12\n.dc VI {-full / 2 - 1:g} {full / 2 + 1:g} 0.25 VS 0 {full:g} 0.5\n.control\nrun\nwrdata {{out}} v(o)\n.endc\n.end\n")
    with tempfile.TemporaryDirectory() as d:
        out = os.path.join(d, "o.txt"); p = os.path.join(d, "x.cir"); open(p, "w").write(cir.replace("{out}", out))
        r = subprocess.run(["nice", "-n", str(max(0, 10 - os.nice(0))), "ngspice", "-b", p], capture_output=True, text=True)
        if not os.path.exists(out): return False, "no DC solution: " + (r.stdout + r.stderr)[-300:]
        # (2026-12-16) exit 0, no error, the sweep at its stop, not every value constant (a dead model reads as 'monotone')
        try: ngcheck.check(open(p).read(), r, tag=part, cwd=d)
        except RuntimeError as e: return False, str(e)[:300]
        v = np.loadtxt(out)[:, 1]
    nin = int(round((full + 2) / 0.25)) + 1; spans = np.arange(0, full + 0.25, 0.5)
    if len(v) != nin * len(spans): return False, f"{len(v)} points, expected {nin * len(spans)} (a span did not solve)"
    v = v.reshape(len(spans), nin); worst = (0.0, None)
    for s, row in zip(spans, v):
        d = np.diff(row).min()
        if d < worst[0]: worst = (d, s)
    ok = worst[0] > -1e-3
    return ok, ("monotone at every span" if ok else f"output falls {-worst[0] * 1e3:.1f} mV for a 0.25 V input step at {worst[1]:g} V of span")
if __name__ == "__main__":
    bad = 0
    for part, full in PARTS:
        ok, msg = check(part, full); bad += not ok
        print(f"{part:8s} supplies 0-{full:g} V: {'PASS' if ok else 'FAIL'} ({msg})", flush=True)
    sys.exit(1 if bad else 0)
