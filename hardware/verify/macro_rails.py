"""(2026-12-17, the design review's requirements from Hanwell's cross-check) two cases the family checker's fixed states do not sweep:
  held: the output held at mid-supply (a 0 V source through 100 ohm, the part a follower driven to +5 V through 10k so it
        sources) while the positive rail is swept from nominal to 0 and on to -1 V (and the mirror: driven to -5 V, the negative
        rail swept up). By Kirchhoff over the part, the current from ground into it (the sum of its pin currents) must stay under
        1 uA + 0.05 % of the load current at every point: the output current is what the rails and the input deliver. The positive
        pin's most negative current is reported as information: once the rail is below the input or the output, the part's own
        steering diodes conduct into it, as a real part's do.
  crossed 3 V: rails crossed by 3 V (vcc -1.5, vee +1.5), the inputs through 10M: an operating point exists, and the supply pins
        carry no current that deepens the crossing (> 1 uA); a restoring current (the part's own steering diodes) is reported.
Each part card in spice/models.lib (both cores). ngspice .dc / .op, nice 10.   macro_rails.py   exit 1 on any FAIL"""
import os, re, subprocess, sys, tempfile
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); LIB = os.path.join(os.path.dirname(HERE), "spice", "models.lib")
PARTS = {"OPA2134": 15, "OPA2140": 15, "OPA1655": 15, "LM3886": 28, "LM3886_IQMAX": 28}
def ng(deck):
    with tempfile.TemporaryDirectory() as d:
        p = os.path.join(d, "x.cir"); open(p, "w").write(deck)
        r = subprocess.run(["nice", "-n", str(max(0, 10 - os.nice(0))), "ngspice", "-b", p], capture_output=True, text=True, timeout=300)
        return r.stdout + r.stderr, d
def held(part, h, sign):
    sweep, fixed = ("VCC", f"VEE vee 0 DC {-h}") if sign > 0 else ("VEE", f"VCC vcc 0 DC {h}")
    src = f"VCC vcc 0 DC {h}" if sign > 0 else f"VEE vee 0 DC {-h}"
    rng = f"{h} -1 -0.05" if sign > 0 else f"{-h} 1 0.05"
    with tempfile.TemporaryDirectory() as d:
        out = os.path.join(d, "o.txt")
        deck = f"""* held {part}
.include {LIB}
{src}
{fixed}
VPP vcc vcp DC 0
VPN vcn vee DC 0
VIN inx 0 DC {5 * sign}
RIN inx inp 10k
X1 inp out out vcp vcn {part}
VLD out ld DC 0
RLD ld 0 100
.options gmin=1e-12 itl1=500 itl6=200
.control
dc {sweep} {rng}
wrdata {out} i(VPP) i(VPN) i(VLD) i(VIN) v(out)
.endc
.end
"""
        p = os.path.join(d, "x.cir"); open(p, "w").write(deck)
        r = subprocess.run(["nice", "-n", str(max(0, 10 - os.nice(0))), "ngspice", "-b", p], capture_output=True, text=True, timeout=300)
        if not os.path.exists(out): return None
        a = np.loadtxt(out)
    v, ip, inn, ild, iin, vo = a[:, 0], a[:, 1], a[:, 3], a[:, 5], a[:, 7], a[:, 9]
    ignd = ild - ip + inn + iin                  # into the part from ground (VIN's branch current is into its + node)
    worst = np.max(np.abs(ignd) - (1e-6 + 5e-4 * np.abs(ild)))
    dirn = min(np.min(ip), np.min(inn))          # ip: into the + pin; inn: out of the - pin; both >= 0 for a part that never back-feeds
    return len(v), float(np.max(np.abs(ignd))), float(worst), float(dirn), float(np.max(np.abs(ild)))
def crossed3(part):
    deck = f"""* crossed 3 {part}
.include {LIB}
VCC vcc 0 DC -1.5
VEE vee 0 DC 1.5
VPP vcc vcp DC 0
VPN vcn vee DC 0
VIN inx 0 DC 0
RIN inx inp 10Meg
X1 inp out out vcp vcn {part}
.options gmin=1e-12 itl1=500 itl6=200
.control
op
print i(VPP) i(VPN) v(out)
.endc
.end
"""
    o, _ = ng(deck)
    g = lambda k: (lambda m: float(m.group(1)) if m else None)(re.search(rf"{k} = (\S+)", o, re.I))
    return g(r"i\(vpp\)"), g(r"i\(vpn\)"), g(r"v\(out\)")
bad = 0
for part, h in PARTS.items():
    for sign in (1, -1):
        r = held(part, h, sign); nm = f"{part:13s} held mid, {'+' if sign > 0 else '-'} rail {'down' if sign > 0 else 'up'}"
        if r is None: print(f"{nm}: no solution  FAIL"); bad += 1; continue
        n, ig, w, dirn, il = r; ok = w <= 0; bad += not ok
        print(f"{nm}: {n} points, load up to {il * 1e3:.3f} mA, from ground at most {ig * 1e6:.4f} uA, supply pins' least current {dirn * 1e3:+.4f} mA (information)  {'ok' if ok else 'FAIL'}")
    ip, inn, vo = crossed3(part)
    if None in (ip, inn, vo): print(f"{part:13s} crossed 3 V: no operating point  FAIL"); bad += 1; continue
    ok = ip < 1e-6 and inn < 1e-6; bad += not ok
    print(f"{part:13s} crossed 3 V: I+ {ip * 1e6:+.3f} uA  I- {inn * 1e6:+.3f} uA (negative = restoring, the part's own diodes)  out {vo:+.4f} V  {'ok' if ok else 'FAIL'}")
print(f"macro_rails: {bad} FAIL"); sys.exit(1 if bad else 0)
