"""Static transfer curves of each nonlinear stage, by ngspice DC sweeps of the stage alone with design.py's values
(SPDX-License-Identifier: AGPL-3.0-or-later). Used by the fast design model (tools/surrogate.py); SPICE transients verify."""
import os, sys, numpy as np
from spice import run, wr, N, D
INC = f".include {os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'spice', 'models.lib')}\n"
SUP = f"VJ vj 0 {D.VJ}\nVP15 vp15 0 15\nVN15 vn15 0 -15\n"

card = lambda body: N.cards(body) if N.JFET == "J201MX" else body   # every J201 on the netlist's card

def sweep(body, out, lo, hi, n=801, src="VIN"):
    txt = "* curve\n" + INC + SUP + card(body) + f".dc {src} {lo} {hi + 1e-3 * (hi - lo) / (n - 1):.12g} {(hi - lo) / (n - 1):.9g}\n.control\nrun\nwrdata @D@/c.txt v({out})\n.endc\n.end\n"
    d, o = run(txt, "curve")
    x, (y,) = wr(d + "/c.txt", 1)
    return x, y

def op_id(body, nm):
    import re
    d, o = run("* op\n" + INC + SUP + card(body) + f".control\nop\nprint @{N.jfet(nm.upper())}[id]\n.endc\n.end\n", "op")
    return float(re.search(r"= ([-\d\.e\+]+)", o.split(f"@{N.jfet(nm.upper())}[id]")[-1]).group(1))

def q1(lo=-4, hi=4):
    q = D.Q1; vref = D.VJ * D.VREF_DIV[1] / sum(D.VREF_DIV)
    vsb = op_id(f"JQ1 d1 g1 s1 J201\nVG g1 0 {vref:.6g}\nRD1 vj d1 {q['Rd']:g}\nRS1A s1 s1b {q['Rs_a']:g}\nRS1B s1b 0 {q['Rs_b']:g}\n", "q1") * q["Rs_b"]
    # the bypassed Rs_b holds its DC voltage at audio (47 uF): a source at that voltage
    b = f"VIN g1x 0 0\nVR g1 g1x {vref:.6g}\nJQ1 d1 g1 s1 J201\nRD1 vj d1 {q['Rd']:g}\nRS1A s1 s1b {q['Rs_a']:g}\nVSB s1b 0 {vsb:.6g}\n"
    return sweep(b, "d1", lo, hi)

def q2(lo=-3, hi=3):
    q = D.Q2
    vsb = 0.204   # (2026-12-27) s2b at rest, held there by the bias's follower
    b = f"VIN g2 0 0\nJQ2 d2 g2 s2 J201\nRD2 vj d2 {q['Rd']:g}\nRS2A s2 s2b {q['Rs_a']:g}\nVSB s2b 0 {vsb:.6g}\n"
    return sweep(b, "d2", lo, hi)

def q2_table(dg=0.005, dv=0.125):
    """(2026-12-10) Q2's drain current as a function of (gate, drain) voltage, for tools/q2stage.py: JQ2 with RS2A and RS2B's
    idle DC (VSB), gate swept -3..3 V, drain 0..22.5 V. Returns dict(g, v, i[g, v] (A, into the drain), vsb, Rd, vj, Rs_b, Cs_b)"""
    q = D.Q2
    raise SystemExit("tools/q2stage.py charges s2b through a resistor to ground; since 2026-12-27 a follower holds it")
    vsb = 0.0
    txt = ("* q2 table\n" + INC + SUP + card(f"VG g2 0 0\nVD d2 0 0\nJQ2 d2 g2 s2 J201\nRS2A s2 s2b {q['Rs_a']:g}\nVSB s2b 0 {vsb:.9g}\n") +
           f".dc VG -3 3 {dg:g} VD 0 22.5 {dv:g}\n.control\nrun\nwrdata @D@/t.txt -i(VD)\n.endc\n.end\n")
    d, o = run(txt, "q2tab"); a = np.loadtxt(d + "/t.txt")
    g = np.round(np.arange(-3, 3 + dg / 2, dg), 9); v = np.round(np.arange(0, 22.5 + dv / 2, dv), 9)
    assert a.shape[0] == len(g) * len(v) and np.allclose(a[: len(g), 0], g, atol=1e-6), "unexpected sweep layout"
    return dict(g=g, v=v, i=a[:, 1].reshape(len(v), len(g)).T.copy(), vsb=vsb, Rd=q["Rd"], vj=D.VJ, Rs_b=q["Rs_b"], Cs_b=q["Cs_b"])

def clipj(lo=-15, hi=15, n=4001):
    # (2026-12-10: was -3..3 V, 801 points: past +3 V the curve was held, but the drain keeps falling there (the source follows the
    # gate, so the tail current rises), and the netlist's cp reaches -10 / +4.2 V at Gain / Treble / Bass 10; same 7.5 mV step)
    j = D.CLIPJ
    rs = max(j.get("Rsd", 0.0), 1e-3)
    b = (f"VIN gja 0 0\nJQ3A d3a gja s3a J201\nJQ3B d3b 0 s3b J201\nRS3A s3a s3 {rs:g}\nRS3B s3b s3 {rs:g}\nRT3 s3 vn15 {j['Rt']:g}\nRD3A vj d3a {j['Rd']:g}\nRD3B vj d3b {j['Rd']:g}\n"
         f"EJ cja 0 d3a 0 {j['Rdiv_b'] / (j['Rdiv_t'] + j['Rdiv_b']):.6g}\n")
    return sweep(b, "cja", lo, hi, n=n)

def clipl(lo=-3, hi=3):
    import netlist as N
    l = D.CLIPL
    b = f"VIN cp 0 0\nRLI cp cln {l['Ri']:g}\nRLF cln cla {l['Rf']:g}\n" + N.clip_strings(l) + "\nXCL 0 cln cla vp15 vn15 OPA2134\n"
    return sweep(b, "cla", lo, hi)

def drv(lo=-2, hi=2, rail=26.2):
    d = D.DRV
    # (2026-12-09) the pair runs from the regulated rails (SUP: VJ and VN15); `rail` no longer enters
    b = (f"VIN g4a 0 0\nJQ4A d4a g4a s4 J201\nJQ4B d4b 0 s4 J201\nRT4 s4 vn15 {d['Rt']:g}\n"
         f"RD4A vj d4a {d['Rd']:g}\nRD4B vj d4b {d['Rd']:g}\n")
    return sweep(b, "d4b", lo, hi)

if __name__ == "__main__":
    for nm, fn in (("q1", q1), ("q2", q2), ("clipj", clipj), ("clipl", clipl), ("drv", drv)):
        x, y = fn(); i0 = np.argmin(abs(x)); g = np.gradient(y, x)
        print(f"{nm:6s} out(0) {y[i0]:+.3f}  small-signal gain {g[i0]:+.2f}  out range {y.min():+.2f}..{y.max():+.2f}")
