"""The output coil's substitution window (SPDX-License-Identifier: AGPL-3.0-or-later). KEPT CHECK (2026-12-16, the design review; moved
from the work area 2026-12-16), with outlr.py final and outvoice.py: rerun when anything between the infrasonic stage and the jack changes.
(2026-12-16) the coil's substitution window with the correction's own tolerances: the response into the amp's own speaker against
today (the circuit without the coil), for L at the window's ends and the nominal (OW_LS, default 29 / 33 / 36 uH), DCR (OW_DCRS,
default 0.05 and 0.10), and the shelf's eight corners (design.PAHP_SHELF_STAGED: RPHF and RPHG +-1 %, CPHG C0G +-5 %), at both chip
bandwidths. Acceptance: within 0.1 dB, 62 Hz-10 kHz.
It adds the coil and the shelf itself (outlr.resp), so it builds on the circuit without them: RH_PAOUT defaults to "off" here (set
before design.py is imported); RH_PAHP stays at design.py's default (the stage).
    python hardware/verify/outwin2.py
    OW_LS=29e-6,29.1e-6,30e-6,30.9e-6,36e-6 OW_DCRS=0.035,0.045,0.10 python hardware/verify/outwin2.py    (the 000-0060 window, outwin60)
Prints the table; writes nothing."""
import itertools, os
os.environ.setdefault("RH_PAOUT", "off")   # (2026-12-16, on moving here: the tree's default is now "on", the coil fitted)
import numpy as np, outlr as O
LS = [float(x) for x in os.environ.get("OW_LS", "29e-6,33e-6,36e-6").split(",")]   # (2026-12-16) the window's L and DCR points
DCRS = [float(x) for x in os.environ.get("OW_DCRS", "0.05,0.10").split(",")]
SH = O.D.PAHP_SHELF_STAGED   # (2026-12-16) the staged shelf's own values
ref = {g: O.resp(None, g, dcr=0.07) for g in (8e6, 2e6)}; worst = (0, None)
for l, dcr in itertools.product(LS, DCRS):
    w = (0, None)
    for a, b, c, g in itertools.product((0.99, 1.01), (0.99, 1.01), (0.95, 1.05), (8e6, 2e6)):
        h = O.resp((l, 10.0), g, dcr=dcr, sk=(SH['Rf'] * a, SH['Rg'] * b, SH['C'] * c)) - ref[g]; e = np.abs(h).max()
        if e > w[0]: w = (e, (a, b, c, g))
    print(f"L {l * 1e6:.1f} uH DCR {dcr:.3f}: worst over the shelf's corners and both bandwidths {w[0]:.3f} dB at {w[1]}", flush=True)
    if w[0] > worst[0]: worst = (w[0], (l, dcr) + w[1])
print(f"window worst {worst[0]:.3f} dB at {worst[1]}: {'ok' if worst[0] <= 0.1 else 'FAIL'}")
