"""Q2 as a circuit in the surrogate (SPDX-License-Identifier: AGPL-3.0-or-later), 2026-12-10.

Until today the surrogate ran Q2 as its unloaded DC curve (VJ through RD2 alone, RS2B's bypass held at its idle DC) followed by
the small-signal filter of its loaded drain. Unloaded, the drain bottoms near 0.6 V and the curve flattens there; in the circuit
CST's charge holds the drain up, so Q2 keeps pulling current, and the bypass cap CS2B charges as the mean current rises. At the
hot note (Gain / Master / Treble / Bass / Sag 10) the curve scheme put d2's floor at 7.4 V (SPICE 1.5 V), its mean shift at
-222 mV (SPICE -268) and 0-20 Hz content at -4.4 dB; downstream, g4a's slow content (the J pair's bias shift under hard playing)
came out at half SPICE's. This module solves the stage itself: the drain current I(g2, d2) from an ngspice 2-D DC sweep (curves.q2_table),
the drain's real load (RD2 to VJ; CST in series with RSTT + RSTB, read from the netlist), and s2b's RS2B || CS2B, stepped sample by sample
in C (q2stage.c, built on first use). Output: the loaded drain voltage d2 (V), so the filter to cp is the plain ratio H(cp) / H(d2)."""
import ctypes, hashlib, os, subprocess, sys, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
SRC = os.path.join(HERE, "q2stage.c")
BUILD = os.environ.get("RH_BUILD", os.path.join(ROOT, "work", "build"))
_LIB = None

def lib():
    global _LIB
    if _LIB is None:
        src = open(SRC, "rb").read(); so = os.path.join(BUILD, f"q2stage_{hashlib.sha256(src).hexdigest()[:12]}.so")
        if not os.path.exists(so):
            os.makedirs(BUILD, exist_ok=True); tmp = so + f".{os.getpid()}"
            subprocess.run(["cc", "-O2", "-shared", "-fPIC", "-o", tmp, SRC], check=True); os.replace(tmp, so)
        L = ctypes.CDLL(so); P = ctypes.POINTER(ctypes.c_double)
        L.q2run.argtypes = [ctypes.c_int, P, P, P, P, ctypes.c_int, ctypes.c_int] + [ctypes.c_double] * 13
        L.q2run.restype = ctypes.c_int
        L.q2eval.argtypes = [ctypes.c_int, P, P, P, P, ctypes.c_int, ctypes.c_int] + [ctypes.c_double] * 4; L.q2eval.restype = None; _LIB = L
    return _LIB

def load(kn=None):
    """the drain's load from the netlist: CST from d2 into sta, then the resistance from sta to ground through cpi (RSTT + RSTB;
    the buffer XB3 at cpi draws nothing). Returns (C, Rl)"""
    sys.path.insert(0, os.path.join(ROOT, "hardware")); import netlist as N
    from surrogate import _sval
    el = {}
    for l in N.build(kn or {}).splitlines():
        f = l.split()
        if len(f) >= 4 and f[0][:1] in ("R", "C"): el[f[0]] = (f[1], f[2], _sval(f[3]))
    on = lambda n: sorted(k for k, (a, b, v) in el.items() if n in (a, b))
    assert el["CST"][:2] == ("d2", "sta") and on("sta") == ["CST", "RSTT"] and el["RSTT"][:2] == ("sta", "cpi") and on("cpi") == ["RSTB", "RSTT"] \
        and set(el["RSTB"][:2]) == {"cpi", "0"} and on("d2") == ["CST", "RD2"], "Q2's drain load is not CST -> RSTT -> RSTB: update q2stage"
    return el["CST"][2], el["RSTT"][2] + el["RSTB"][2]

def idle(table):
    g, v, i = table["g"], table["v"], table["i"]; k = int(np.argmin(abs(g))); row = i[k]; rd = table["Rd"]; vj = table["vj"]
    lo, hi = 0.0, float(v[-1])
    for _ in range(80):
        mid = 0.5 * (lo + hi); lo, hi = (mid, hi) if (vj - mid) / rd - np.interp(mid, v, row) > 0 else (lo, mid)
    return 0.5 * (lo + hi)

def run(g2, table, load_cr, sr, with_sb=False):
    """the loaded drain d2 (absolute, V) for the gate voltage g2 (V, idle 0) at sample rate sr; table from curves.q2_table"""
    g, v, i = table["g"], table["v"], table["i"]; C, Rl = load_cr
    T = np.ascontiguousarray(i, float); x = np.ascontiguousarray(np.clip(np.asarray(g2, float), g[1], g[-2]))
    d = np.empty(len(x)); sb = np.empty(len(x)); P = lambda a: a.ctypes.data_as(ctypes.POINTER(ctypes.c_double))
    bad = lib().q2run(len(x), P(x), P(d), P(sb), P(T), len(g), len(v), float(g[0]), float(g[1] - g[0]), float(v[0]), float(v[1] - v[0]),
                      float(table["Rd"]), float(Rl), float(C), 1.0 / sr, float(table["vj"]), idle(table), float(table["Rs_b"]),
                      float(table["Cs_b"]), float(table["vsb"]))
    if bad: raise RuntimeError(f"q2stage: {bad} samples did not converge")
    return (d, sb) if with_sb else d

def interp(table, g, v):
    """the C solver's interpolant I(g, v) (A), for tests"""
    gg, vv, i = table["g"], table["v"], table["i"]; T = np.ascontiguousarray(i, float)
    g = np.ascontiguousarray(np.asarray(g, float)); v = np.ascontiguousarray(np.asarray(v, float)); out = np.empty(len(g))
    P = lambda a: a.ctypes.data_as(ctypes.POINTER(ctypes.c_double))
    lib().q2eval(len(g), P(g), P(v), P(out), P(T), len(gg), len(vv), float(gg[0]), float(gg[1] - gg[0]), float(vv[0]), float(vv[1] - vv[0]))
    return out
