"""The speaker switch's closing at its corners (SPDX-License-Identifier: AGPL-3.0-or-later), 2026-12-23: design.DC_PROTECT alone, the + reservoir a source.
  low    108 V mains, 0 C (the largest VBE), gain under the sheet's minimum (BF 180), RLED, RPDL, RPDB +1 %, CPDL and the hold's capacitor +10 %: it must close; then
         the reservoir sags to 16.5 V, under the mute's lowest trip (16.59 V) and so under anything full power can do while the amp still plays, for 8 s: it must stay closed
  high   132 V mains with the transformer unloaded (31.8 V), both rails whole at t = 0 (faster than any real one), 70 C, BF 350, the parts' other ends: not before 0.175 s
  sag    nominal, the reservoir jumping between 16.5 and 30 V (10 ms edges, every 0.25 s) from 3 s on: nothing the rail does while playing may open it
  again  nominal; both rails to 0 in 30 ms at 3 s and back 0.1 s later: the hold must have reset (the switch open for 0.175 s or more after the rails return)
  nom    the design's own parts at 120 V, 25 C
    switch_corner.py"""
import os, re, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [os.path.join(os.path.dirname(os.path.dirname(HERE)), "tools"), HERE]
import slot
from spice import run, wr, N, D
SAG = 16.5
CASES = {"low": (24.5, SAG, 0, 180, {"RLED": 1.01, "RPDL": 1.01, "RPDB": 1.01, "CPDL": 1.1, "CHD": 1.1, "RHD": 1.01, "RHDE": 1.01}),
         "high": (31.8, None, 70, 350, {"RLED": 0.99, "RPDL": 0.99, "RPDB": 0.99, "CPDL": 0.9, "CHD": 0.9, "RHD": 0.99, "RHDE": 0.99}), "sag": (27.3, "jump", 70, 350, {}), "again": (27.3, "again", 25, None, {}), "nom": (27.3, None, 25, None, {})}
def deck(vp, sag, temp, bf, tol):
    os.environ["RH_SWSMOOTH"] = "1"
    try: b = D.part_netlist(D.DC_PROTECT, "ao", "spk", "0", "vpr")
    finally: del os.environ["RH_SWSMOOTH"]
    for n, k in tol.items(): b = N.swap(b, rf"^({n} \S+ \S+) (\S+)", lambda m: f"{m[1]} {float(m[2]) * k:g}")
    if bf: b = b.replace("Bf=350", f"Bf={bf:g}")
    v15 = "PWL(0 0 1m 15)"
    if sag == "jump": src = "PWL(0 0 1m 27.3 3 27.3 " + " ".join(f"{3 + k / 4 + .01:g} {30 if k % 2 else SAG:g} {3.25 + k / 4:g} {30 if k % 2 else SAG:g}" for k in range(16)) + ")"
    elif sag == "again": src = f"PWL(0 0 1m {vp:g} 3 {vp:g} 3.03 0 3.13 0 3.131 {vp:g})"; v15 = "PWL(0 0 1m 15 3 15 3.03 0 3.13 0 3.131 15)"
    else: src = f"PWL(0 0 1m {vp:g} 4 {vp:g} 4.2 {sag:g})" if sag else f"PWL(0 0 1m {vp:g})"
    return (f"* the speaker switch at a corner\n.include {N.MODELS}\nVPRS vpr 0 {src}\nVP15 vp15 0 {v15}\nVN15 vn15 0 -15\nVAO ao 0 0\nVSK sk 0 0\nRJ spj spk 0.04\nRSPK spk 0 6.05\n" + b
            + f".temp {temp}\n.options method=gear reltol=1e-4 abstol=1e-10\n.tran 1m {12 if sag else 4} 0 0.5m\n.control\nrun\nwrdata @D@/o.txt v(xspk.g,xspk.s) i(vled) v(pdl) v(hdb)\n.endc\n.end\n")
def main():
    bad = 0
    for nm, c in CASES.items():
        with slot.spice_slot(): d, o = run(deck(*c), "swc")
        t, (g, i, p, z) = wr(d + "/o.txt", 4); k = g > 4.5; tc = float(t[k.argmax()]) if k.any() else None; again = c[1] == "again"; end = 1e3 * float(i[-1]); last = float(g[t > 2.5].min())
        if again:
            m = t > 3.131; on = g[m] > 1.0; u = float(t[m][on.argmax()]) - 3.131 if on.any() else 9.0; last = float(g[-1]); ok = 0.175 <= u < 3 and last > 4.5
            print(f"  again: open for {u:.3f} s after the rails return")
        else: ok = tc is not None and tc < 3.0 and last > 4.5 and (nm != "high" or tc >= 0.175)
        bad += not ok
        print(f"  {nm:5s} {c[0]:g} V{' then ' + str(c[1]) if c[1] else ''}, {c[2]} C: closes at {tc if tc is None else round(tc, 3)} s, VGS at least {last:.2f} V after, LED {end:.1f} mA, delay node {p[-1]:.2f} V, the hold's base {z[t > 2.5].max():.2f} V  {'ok' if ok else 'FAIL'}")
    print("switch_corner:", "FAIL" if bad else "PASS"); return bad
if __name__ == "__main__": sys.exit(1 if main() else 0)
