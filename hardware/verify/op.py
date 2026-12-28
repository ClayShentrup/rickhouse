"""Operating point: every JFET's Id, Vds, Vgs and power against the J201 data sheet; every op-amp output (SPDX-License-Identifier: AGPL-3.0-or-later)
J201 limits (Fairchild/onsemi data sheet): VDG 40 V, VGS -40 V, gate forward current 50 mA, PD 625 mW (TO-92) / 350 mW (SOT-23)."""
import sys, json, re
from spice import run, N, D
kn = json.loads(sys.argv[1]) if len(sys.argv) > 1 else {}
txt = N.build(kn, supply="dc")
jf = re.findall(r"^X?J(\w+) (\w+) (\w+) (\w+) J201", txt, re.M)
ops = re.findall(r"^X(\w+) (\w+) (\w+) (\w+) (\w+) (\w+) (\w+)$", txt, re.M)
ctl = [".control", "op"]   # (as a command, not a card: with the card ngspice lists every model's parameters, and one of the level 2 JFET's has no value to show)
for nm, d, g, s in jf:
    ctl.append(f"print @{N.jfet(nm)}[id] " + " ".join(f"v({n})" for n in (d, g, s) if n != "0"))   # (ground is no vector: its print line failed)
for nm, ip, im, o, *_ in ops:
    if o != "0": ctl.append(f"print v({o})")
ctl += ["print v(vps) v(vns) v(vref) v(vc) v(env)", ".endc", ".end"]
d, out = run(txt + "\n".join(ctl), "op")
vals = dict(re.findall(r"^([@\w\[\]\(\)\.]+) = ([-\d\.e\+]+)", out, re.M))
def v(n): return 0.0 if n == "0" else float(vals[f"v({n.lower()})"])   # (ngspice prints node names lower-case)
print("JFET     Id(mA)  Vds(V)  Vgs(V)  Vdg(V)  P(mW)   limits: Vdg<=40, P<=350 (SOT-23)")
for nm, dn, gn, sn in jf:
    i = float(vals[f"@{N.jfet(nm)}[id]"]); vd, vg, vs = v(dn), v(gn), v(sn)
    print(f"J{nm:6s} {i*1e3:7.3f} {vd-vs:7.2f} {vg-vs:7.3f} {vd-vg:7.2f} {i*(vd-vs)*1e3:6.2f}")
print("op-amp outputs (V):", " ".join(f"{o}={v(o):+.3f}" for nm, ip, im, o, *_ in ops))
print("rails:", {k: round(v(k), 3) for k in ("vps", "vns", "vref", "vc", "env")})
