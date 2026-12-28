"""Shade by itself (SPDX-License-Identifier: AGPL-3.0-or-later), 2026-12-23: its own netlist lines (netlist.build's, untouched) driven at cw.
ramp    3.16 kHz from 30 mV to 6 V peak and back, 1 s in all: the band at so against the input. Its slope may not go negative (the output
        falling as you play harder), nor the band differ between up and down by more than the release explains.
burst   0.3 V, 3 V for 150 ms, 0.3 V: after the 3 V arrives the band must settle without ringing (hunting), and after it leaves recover
        without going over its settled level.
Per case: full cut (dB), the least and greatest slope, the band's overshoot under / over its settled level, recovery to 0.5 dB, vc and the rectifier's highest output.
    shade_loop.py [--shades 10,5,2.5] [--parts]        RH_SHADE=old: the chain before"""
import argparse, os, re, sys, tempfile, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [HERE, os.path.join(os.path.dirname(os.path.dirname(HERE)), "tools")]
from spice import run, wr, N, D
import di, stages as ST
SR = 96000; F = 3162.0
PRE = ("RBP", "CBP", "XBP", "RSHD", "RV", "JQ5", "XJQ5", "RSH1", "RSHF", "XSH", "CHP", "RHP", "RFW", "DFW", "XFW", "DENV", "RATT", "CENV", "RREL", "XEB", "RSO", "RTQ5", "RSG", "RSF", "XVC", "DVCC", ".MODEL J201Q5", "+", "VP15", "VN15", ".INCLUDE")
def block(shade, part):
    j = None if part == "card" else {"Q5": dict(beta=ST.PARTS[part][0], vp=ST.PARTS[part][1])}
    import re
    t = N.build({"shade": shade}, jfets=j); own = "".join(re.findall(r"^\.subckt J201MX_Q5 .*?^\.ends \S+\n", t, re.M | re.S)); t = re.sub(r"^\.subckt J201MX_.*?^\.ends \S+\n", "", t, flags=re.M | re.S)
    return "\n".join(l for l in t.splitlines() if l.upper().startswith(PRE)) + "\n" + own + "RLOAD so 0 6.667k\n"
def sim(x, shade, part):
    d = tempfile.mkdtemp(prefix="shl_", dir=os.path.join(os.path.dirname(os.path.dirname(HERE)), "work")); di.write_source(d + "/x.txt", x, SR); T = len(x) / SR
    t = "* Shade alone\n" + block(shade, part) + f"ACW %v([cw]) cws\n.model cws filesource (file=\"{d}/x.txt\" amploffset=[0] amplscale=[1] timeoffset=0 timescale=1 timerelative=false amplstep=false)\n"
    _, o = run(t + f".options interp method=gear maxord=2 reltol=5e-4 abstol=1e-9 vntol=2e-6\n.save v(so) v(vc) v(fwr) v(env)\n.tran {1 / SR:.12g} {T:.9g} 0 {1 / SR:.12g}\n.control\nrun\nwrdata {d}/o.txt v(so) v(vc) v(fwr) v(env)\n.endc\n.end\n", "shl")
    q = np.loadtxt(d + "/o.txt"); __import__("shutil").rmtree(d); return [q[:len(x), 2 * k + 1] for k in range(4)]
def env(y, ms=2):
    n = int(ms * 1e-3 * SR); w = np.exp(-2j * np.pi * F * np.arange(len(y)) / SR); z = np.convolve(y * w, np.ones(n) / n, "same"); return 20 * np.log10(2 * abs(z) + 1e-9)
def case(shade, part):
    n = SR // 2; L = np.r_[np.linspace(20 * np.log10(0.03), 20 * np.log10(6), n), np.linspace(20 * np.log10(6), 20 * np.log10(0.03), n)]
    t = np.arange(2 * n) / SR; so, vc, fw, _ = sim(10 ** (L / 20) * np.sin(2 * np.pi * F * t), shade, part); e = env(so, 4); g = np.arange(-28, 14.5, 0.5)
    up = np.interp(g, L[:n], e[:n]); dn = np.interp(g, L[n:][::-1], e[n:][::-1]); s = np.r_[(up[4:] - up[:-4]) / 2, (dn[4:] - dn[:-4]) / 2]
    a = np.r_[np.full(int(.1 * SR), .3), np.full(int(.15 * SR), 3.0), np.full(int(.25 * SR), .3)]; tb = np.arange(len(a)) / SR; b, *_ = sim(a * np.sin(2 * np.pi * F * tb), shade, part); e = env(b); i, k = int(.1 * SR), int(.25 * SR)
    hold = e[k - 960]; seg = e[i + int(.004 * SR):k - 400]; m = np.argmin(seg); rec = e[k + 300:-400]; fin = rec[-1]; r = np.flatnonzero(abs(rec - fin) > 0.5)
    print(f"Shade {shade:4g} {part:17s} full cut {min(up - g):6.2f} dB  slope {s.min():+.2f} .. {s.max():+.2f}  down-up {(dn - up).min():+.2f} .. {(dn - up).max():+.2f}  burst: under {seg.min() - hold:+.2f}, back over {seg[m:].max() - hold:+.2f} dB; "
          f"after: over {rec.max() - fin:+.2f} dB, recovered in {1e3 * (300 + (r[-1] if len(r) else 0)) / SR:.0f} ms  vc {vc.max():+.2f} V, rectifier {fw.max():.2f} V", flush=True)
    return s.min(), rec.max() - fin
if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--shades", default="10,5,2.5"); ap.add_argument("--parts", action="store_true"); a = ap.parse_args()
    R = [case(float(s), "card") for s in a.shades.split(",")] + ([case(10.0, p) for p in ST.PARTS if p.startswith("sheet")] if a.parts else [])
    bad = sum(s < -0.02 or o > 0.5 for s, o in R); print(f"shade_loop: {'PASS' if not bad else 'FAIL'}, {bad} of {len(R)} cases with a falling band (slope under -0.02) or a swell over 0.5 dB")
