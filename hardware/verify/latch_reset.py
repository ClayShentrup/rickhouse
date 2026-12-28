"""How long the amp must be off before the short detector's latch lets go (SPDX-License-Identifier: AGPL-3.0-or-later), 2026-12-16; a kept check since 2026-12-23, on the design's
own parts (design.DC_PROTECT's latch, delay and Darlington, as latch_dc.py). A trip at 1.0 s; the mains off at 1.5 s, the + reservoir falling as in a power-cycle run's own power-off
(DECAY); the mains back after each off time. Released: the delay node above 3 V 0.6 s into the next power-on. It must be released after 7 s off at 0, 27 and 70 C (as before the BC846Bs), and still
latched after 1 s, so that a quick flick of the switch does not close the amp into the same short without a fresh start.
    latch_reset.py"""
import os, re, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from spice import run, N, D
DECAY = ((0, 27.0), (1, 19.2), (2, 12.3), (3, 7.6), (4, 5.5), (5, 4.4), (7, 2.9), (10, 1.5), (15, 0.5), (20, 0.2))      # s after the mains stops, V
B = D.part_netlist(D.DC_PROTECT, "po", "pox"); g = lambda n: re.search(rf"^{n} .*$", B, re.M).group(0).replace("vpr", "vp"); npn = D.PROT_MODELS.split("\n")[0]
PARTS = "\n".join(g(n) for n in ("RSDC", "QSH", "QSC", "RSCB", "RSHB", "RSM", "CSM", "RBLD", "DSM", "RPDL", "CPDL", "RPDB", "QPDR", "QPDS", "RPDE"))
def pdl(off, temp, bf):
    end = [v for t, v in DECAY if t <= off][-1]; p = "0 0 0.05 27 1.5 27 " + " ".join(f"{1.5 + t:g} {v:g}" for t, v in DECAY[1:] if t <= off) + f" {1.5 + off + .05:g} 27 {1.5 + off + 1:g} 27"
    o = run(f"* latch reset\n.include {N.MODELS}\n{npn.replace('Bf=350', f'Bf={bf:g}')}\nVP vp 0 PWL({p})\n{PARTS}\nRLK vp lk 1.5k\nSTRIG sdc 0 trg 0 SWT\n.model SWT SW(Ron=50 Roff=1e10 Vt=0.5 Vh=0.1)\n"
            f"VTRG trg 0 PULSE(0 1 1.0 1u 1u 5m 100)\n.temp {temp}\n.tran 2m {1.5 + off + 0.7:g} 0 1m\n.control\nrun\nmeas tran a find v(pdl) at=1.4\nmeas tran b find v(pdl) at={1.5 + off + 0.6:g}\n.endc\n.end\n", "lrs")[1]
    return [float(re.search(rf"^{k}\s+=\s+(\S+)", o, re.M)[1]) for k in "ab"]
bad = 0
for temp in (0, 27, 70):
    for bf in (350, 180):
        r = {off: pdl(off, temp, bf) for off in (1, 2, 3, 4, 5, 7, 10, 15)}; rel = [k for k, v in r.items() if v[1] > 3]; ok = max(v[0] for v in r.values()) < 0.1 and 1 not in rel and 7 in rel and 10 in rel and 15 in rel; bad += not ok
        print(f"  {temp:2d} C, BF {bf}: latched at {max(v[0] for v in r.values()):.3f} V; released from {min(rel) if rel else None} s off;  " + " ".join(f"{k}s {v[1]:.2f}" for k, v in r.items()) + ("" if ok else "  FAIL"), flush=True)
print("latch_reset:", "FAIL" if bad else "PASS"); sys.exit(1 if bad else 0)
