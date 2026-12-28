"""Can netlist.reg_draw() be wrong without being seen? (SPDX-License-Identifier: AGPL-3.0-or-later), 2026-12-24.
  fresh   the value kept on disk against one computed now from the same deck (0.1 %)
  moves   10 mA more drawn from each rail in turn must read as 10 mA more on that rail (0.1 mA; the JFET rail 1 mA, 0.02 mA) and nothing on the others
  whole   it is the signal circuit's own draw plus what the protection and the rail mute take with the signal circuit's op-amps, tails and JFETs left out (0.2 mA): neither is missing, neither counted twice
  carried the transformer deck's current sources IREGJ / IREGP / IREGN are that value (0.1 %)
    reg_draw_check.py             the check
    reg_draw_check.py --fault     the same with a kept value 5 mA low on +15 V: it has to FAIL"""
import os, re, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from spice import run, N, D
RAIL = dict(j=(1e-3, 2e-5), p=(1e-2, 1e-4), n=(1e-2, 1e-4))   # the extra load, A; the tolerance
def fresh(extra="", deck=None):
    t = re.sub(r"(?m)^\.end\s*$", "", deck or N.reg_deck()).rstrip("\n")
    _, o = run(t + f"\n{extra}\n.control\nop\nprint i(VJ) i(VP15) i(VN15)\n.endc\n.end\n", "rdc")
    g = lambda k: float(re.search(rf"^\s*{re.escape(k)}\s*=\s*([-+0-9.eE]+)", o, re.M | re.I).group(1))
    return dict(j=-g("i(vj)"), p=-g("i(vp15)") + D.REG_ADJ["iadj_p"], n=g("i(vn15)") + D.REG_ADJ["iadj_n"])
def node(src):
    """the node the ideal source feeds, read from the deck, so that the load goes where the current is read"""
    return re.search(rf"(?m)^{src} (\S+) 0 ", N.build(dict(D.DEFAULTS), supply="dc")).group(1)
def check(rd):
    bad = []; f = fresh()
    bad += [f"kept {k} {rd[k] * 1e3:.3f} mA, fresh {f[k] * 1e3:.3f}" for k in f if abs(rd[k] - f[k]) > 1e-3 * abs(f[k])]
    import mute_block as MB
    s = fresh(deck=N.build(dict(D.DEFAULTS), supply="dc")); b = fresh(deck=f"* the protection and the rail mute alone\n.include {N.MODELS}\nVP15 vp15 0 {D.VOP}\nVN15 vn15 0 {-D.VOP}\nVJ vjx 0 0\nVPR vpr 0 27.5\nVNR vnr 0 -27.5\nVPO po 0 0\nRPOX pox 0 8\nRGPX gp 0 1m\nRMCX mc 0 1meg\n" + D.part_netlist(D.DC_PROTECT, "po", "pox") + MB.netlist(MB.SET))
    b = dict(j=b["j"], p=b["p"] - D.REG_ADJ["iadj_p"], n=b["n"] - D.REG_ADJ["iadj_n"]); print("  the signal circuit " + " / ".join(f"{s[k] * 1e3:.2f}" for k in "jpn") + " mA, the protection and the rail mute " + " / ".join(f"{b[k] * 1e3:.2f}" for k in "jpn") + " mA (JFET rail, +15 V, -15 V)")
    bad += [f"{k}: {f[k] * 1e3:.2f} mA together, {(s[k] + b[k]) * 1e3:.2f} by parts" for k in f if abs(f[k] - s[k] - b[k]) > 2e-4]
    for k, src, sg in (("j", "VJ", 1), ("p", "VP15", 1), ("n", "VN15", -1)):
        i, tol = RAIL[k]; a, b = (node(src), "0") if sg > 0 else ("0", node(src)); q = fresh(f"ITEST {a} {b} DC {i:g}")
        for m in f:
            want = i if m == k else 0.0
            if abs(q[m] - f[m] - want) > tol: bad.append(f"{i * 1e3:g} mA on {k}: {m} moved {(q[m] - f[m]) * 1e3:.3f} mA, not {want * 1e3:g}")
    t = N.build(dict(D.DEFAULTS), supply="xfmr", rails="real")
    for k, nm in (("j", "IREGJ"), ("p", "IREGP"), ("n", "IREGN")):
        v = float(re.search(rf"(?m)^{nm} \S+ \S+ (\S+)", t).group(1))
        if abs(v - f[k]) > 1e-3 * abs(f[k]): bad.append(f"{nm} {v * 1e3:.3f} mA in the transformer deck, {f[k] * 1e3:.3f} computed")
    return not bad, "; ".join(bad) or "kept value fresh, follows 10 mA on each rail, carried by the transformer deck"
if __name__ == "__main__":
    rd = dict(N.reg_draw())
    if "--fault" in sys.argv: rd["p"] -= 5e-3
    ok, line = check(rd); print("reg_draw_check:", "PASS" if ok else "FAIL", line); sys.exit(0 if ok else 1)
