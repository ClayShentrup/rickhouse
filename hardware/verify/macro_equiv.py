"""(2026-12-17, the design review's requirement for the family's corrected macro) the fix moves nothing while the part is powered:
at nominal supply each part card on the current models.lib (spice/opamp_macro.lib's gated macros) against the same card on the
2026-12-16 macro (spice/ref/models_20261216.lib, kept for this check): a follower at several inputs and both driven-hard limits
(open loop, +-0.2 V, into 10k and 2k), output within 2 mV. ngspice .op, nice 10.
    macro_equiv.py        exit 1 on any difference over 2 mV"""
import os, re, subprocess, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__)); SP = os.path.join(os.path.dirname(HERE), "spice")
NEW, REF = os.path.join(SP, "models.lib"), os.path.join(SP, "ref", "models_20261216.lib")
PARTS = {"OPA2134": 15, "OPA1642": 15, "OPA1655": 15, "LM3886": 27.5}
TOL = 2e-3
def op(lib, part, vs, x):
    deck = f"* equiv {part}\n.include {lib}\nVCC vcc 0 DC {vs}\nVEE vee 0 DC {-vs}\n{x}\n.options gmin=1e-12\n.control\nop\nprint v(out)\n.endc\n.end\n"
    with tempfile.TemporaryDirectory() as d:
        p = os.path.join(d, "x.cir"); open(p, "w").write(deck)
        o = subprocess.run(["nice", "-n", str(max(0, 10 - os.nice(0))), "ngspice", "-b", p], capture_output=True, text=True, timeout=60).stdout
    m = re.search(r"v\(out\)\s*=\s*(\S+)", o, re.I); return float(m.group(1)) if m else None
bad = 0
for part, vs in PARTS.items():
    cases = [(f"follower {v:+g} V", f"X1 inp out out vcc vee {part}\nVIN inp 0 DC {v}\nRL out 0 10k") for v in (-0.6 * vs, -0.3 * vs, 0, 0.3 * vs, 0.6 * vs)]
    cases += [(f"driven {s} into {rl}", f"X1 inp 0 out vcc vee {part}\nVIN inp 0 DC {0.2 if s == 'high' else -0.2}\nRL out 0 {rl}") for s in ("high", "low") for rl in ("10k", "2k")]
    for nm, x in cases:
        a, b = op(NEW, part, vs, x), op(REF, part, vs, x)
        ok = a is not None and b is not None and abs(a - b) <= TOL; bad += not ok
        print(f"{part:8s} {nm:22s} new {a!s:>12} old {b!s:>12}  diff {('%.3g mV' % ((a - b) * 1e3)) if None not in (a, b) else 'n/a':>10}  {'ok' if ok else 'FAIL'}")
print(f"macro_equiv: {bad} FAIL"); sys.exit(1 if bad else 0)
