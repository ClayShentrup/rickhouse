"""The mute threshold's window from ridethrough.py's records (SPDX-License-Identifier: AGPL-3.0-or-later), 2026-12-23.
Sensed node: the reservoirs ahead of the Sag resistors (the lower of |vpr|, |vnr|). Upper edge: its lowest level in the 40 ms loss
(a threshold above that mutes on a loss that must be ridden out). Lower edge: its level when the first level to protect is lost in the
lasting loss (the LM3886's +-11 V at the chip, or the op-amps' 6 V span). The time between the node crossing the upper edge for good
and that loss is all the mute has; a third of it is the longest engage time (the margin of three).
Also the chip rail's lowest while playing with the mains on.     mutewindow.py TAG ..."""
import json, os, sys, numpy as np
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
WORK = os.environ.get("RH_RECORDS", os.path.join(ROOT, "work"))
print(f"{'tag':>16} {'sag':>4} | {'mains on: chip':>14} {'node':>6} | {'40 ms loss: chip':>16} {'node':>6} | {'node at first loss':>18} {'window V':>8} | {'gate ms':>8} {'time ms':>8} {'engage/3 ms':>11}")
for tag in sys.argv[1:]:
    m = json.load(open(f"{WORK}/ridethrough_{tag}.json")); g = np.load(f"{WORK}/ridethrough_{tag}.npz"); t = g["_t"]; tl, to = m["t_loss"], m["t_off"]
    chip = np.minimum(g["vps"], -g["vns"]); node = np.minimum(g["vpr"], -g["vnr"]); span = g["vp15"] - g["vn15"]
    on = (t > tl - 0.4) & (t < tl); w = (t >= tl) & (t < tl + 0.1); off = t >= to; hi = float(node[w].min())
    k = np.flatnonzero(off & ((chip < 11.0) | (span < 6.0))); kg = k[0] if len(k) else None
    if kg is None: print(tag, "no gate level reached"); continue
    lo = float(node[kg]); above = np.flatnonzero(off & (t <= t[kg]) & (node >= hi)); t1 = t[above[-1]] if len(above) else to; dt = (t[kg] - t1) * 1e3
    print(f"{tag:>16} {m['knobs'].get('sag', 2):4g} | {chip[on].min():14.2f} {node[on].min():6.2f} | {chip[w].min():16.2f} {hi:6.2f} | {lo:18.2f} {hi - lo:8.2f} | {(t[kg] - to) * 1e3:8.1f} {dt:8.1f} {dt / 3:11.1f}" + ("   OVERLAP" if hi <= lo else ""))
