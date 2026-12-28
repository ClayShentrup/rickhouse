"""The LM3886's loop with the data sheet's excess phase (SPDX-License-Identifier: AGPL-3.0-or-later). KEPT CHECK (2026-12-16, moved
from the work area 2026-12-16), with outlr.py: rerun when anything in the power stage or its load changes.
The power stage (the 30 Hz stage, the output coil 30 uH || 10 ohm and its shelf, as design.py builds it) with the chip as
spice/lmac.lib's LMACJ (a fit to TI SNAS091C Figure 49: the dominant pole at GBW 2 or 8 MHz, two poles at pa = 3.3 MHz and one at
pc = 21 MHz; the fit is the sibling amp Hanwell's), the loop broken inside the chip (VINJ between its gain stages and its output
buffer), so every path back to its inputs (the voltage feedback through RPF and the current feedback through the sense resistor) is
in T = -v(w) / v(wx). Rows: each load, both GBW, the excess poles as fitted and a third lower (pa 2.2 MHz, pc 14 MHz: the figure is
read by eye). Every unity crossing is listed with its phase margin; required >= 45 deg.
Noise gain: |v(po) / (v(pn) - v(pinp))|, least from where T is 20 dB to 10x the last crossover.
    python hardware/verify/fig49loop.py          (RH_PAOUT=off for the circuit without the coil)"""
import os, sys, numpy as np
import outlr as O
from kept_common import D, S, K
LIB = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "spice", "lmac.lib")
def loop(load, gbw, pa, pc, ro=0.1):
    t = O.net({}, load, None, gbw)
    a = "XPA pinp pn po vps vns LM3886"; assert t.count(a) == 1
    t = t.replace(a, f"XPA pinp pn po LMACJ gbw={gbw:g} a0=5.6e5 pa={pa:g} pc={pc:g} ro={ro:g}").replace("VEMF emf 0 DC 0 AC 1", "VEMF emf 0 DC 0")
    t = t.replace("\n", f"\n.include {LIB}\n", 1)
    t += "\n.ac dec 200 1k 200Meg\n.control\nrun\nlet t = -v(xpa.w)/v(xpa.wx)\nlet ng = v(po)/(v(pn)-v(pinp))\nwrdata @D@/l.txt mag(t) cph(t) mag(ng)\n.endc\n.end\n"
    with K.spice_slot(n=3): d, o = S.run(t, "f49")
    f, (tm, tp, ng) = S.wr(d + "/l.txt", 3)
    ph = np.degrees(np.unwrap(tp))
    xs = np.flatnonzero((tm[:-1] >= 1) & (tm[1:] < 1)); xu = np.flatnonzero((tm[:-1] < 1) & (tm[1:] >= 1))
    cr = [(f[i], 180 + ph[i] - 360 * np.round((ph[i] + 180) / 360 - 0.5)) for i in xs]
    cr = [(fc, ((pm + 180) % 360) - 180) for fc, pm in cr]
    k20 = np.flatnonzero((tm[:-1] > 10) & (tm[1:] <= 10)); f20 = f[k20[-1]] if len(k20) else f[0]
    fl = cr[-1][0] if cr else f[-1]; b = (f >= f20) & (f <= 10 * fl)
    return cr, len(xu), float(ng[b].min()), float(f[b][np.argmin(ng[b])])
worst = (999, None)
# (2026-12-16) the chip's output resistance at the family's values: 1 ohm nominal, 0.2 and 3 ohm scored at each (the sheet gives none);
# F49_RO overrides (the first rows of this check, 60.5 deg, were at 0.1 ohm)
ROS = [float(x) for x in os.environ.get("F49_RO", "0.2,1,3").split(",")]
for (pa, pc, lab), ro, gbw, load in [(p, r, g, l) for p in ((3.3e6, 21e6, "fitted"), (2.2e6, 14e6, "a third lower")) for r in ROS for g in (2e6, 8e6) for l in O.LOADS]:
            cr, nup, ngm, fm = loop(load, gbw, pa, pc, ro)
            pms = [pm for _, pm in cr]; mn = min(pms) if pms else float("nan")
            if pms and mn < worst[0]: worst = (mn, (lab, gbw, load, ro))
            print(f"  poles {lab:13s} Ro {ro:g} GBW {gbw/1e6:g} MHz {load:9s}: " + "; ".join(f"crossover {fc/1e3:6.0f} kHz PM {pm:5.1f}" for fc, pm in cr)
                  + (f" (+{nup} upward)" if nup else "") + f" | least noise gain {ngm:5.2f} at {fm/1e3:6.0f} kHz | {'ok' if pms and mn >= 45 else 'UNDER 45'}", flush=True)
print(f"worst phase margin {worst[0]:.1f} deg at {worst[1]}: {'ok' if worst[0] >= 45 else 'FAIL'}")
