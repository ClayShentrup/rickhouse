"""The short detector's bench (SPDX-License-Identifier: AGPL-3.0-or-later). KEPT CHECK (2026-12-16, the design review; moved from the
work area 2026-12-16), with soa.py and latch_dc.py: rerun when the switch block, the sense resistor, the coil or the delay changes.
(2026-12-16) the short detector (spice/short_detect.py) in the power stage with the family's speaker switch: the LM3886 as the
current-limited macro (OPAMPX, isrc = isnk = the sheet's 11.5 A typ or 7 A min), stiff rails at +-30 V (the reservoirs unloaded at
+10 % mains, 132 V: the hottest case for every part), C_RES+ 30 V for the switch's LED, the output coil and correction (design.py's
defaults), the speaker switch and its protection as the design builds them (design.DC_PROTECT; RL / CL replace its delay), the chip's + input driven by a sine.
    python hardware/verify/shortbench.py CASE LOAD AMP FREQ T [ILIM] [RL] [CL]
      LOAD: short (1 mohm at the jack from t = 0) | speaker | 4R | 8R | spk100n | chassis (hot to ground) | sleeve (sk to ground)
            | shortat:T0 | plug:T0:D / pull:T0:D (the jack shorted for D at T0, the speaker in after it / out after it)
      AMP: the sine's peak (V), or rec:NPZ, a recorded + input from powerclip.py (its pinp at 48 kHz, from t = 0), e.g.
           rec:work/verify_kept/powerclip/sk_hot_L12.npz
      env: SB_PON=1 every supply ramps from 0 over 50 ms (power-on); SB_MUTE=s the LM3886's mute hold (default 0.4 s with SB_PON, else
           none); SB_PROBE=1 the legs' collectors on a fixed 5 V (their sink current; the latch never fires)
Prints the switch's state changes, and per retry period the chip's, the switch's, the Zobel's and ROUT's energy and mean power.
Writes the trajectories to work/verify_kept/shortbench/sb_<CASE>.npz (soa.py's input)."""
import os, sys, subprocess, tempfile, shutil, numpy as np
os.environ.setdefault("RH_PAOUT", "on"); os.environ.setdefault("RH_PAHP", "staged")
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); sys.path[:0] = [os.path.join(ROOT, "tools"), os.path.dirname(os.path.abspath(__file__))]
from spice import N, D
import slot
import re
OUT = os.path.join(ROOT, "work", "verify_kept", "shortbench")
case, load, amp_s, freq, T = sys.argv[1], sys.argv[2], sys.argv[3], float(sys.argv[4]), float(sys.argv[5])
if amp_s.startswith("rec:"):   # a recorded + input (powerclip.py's npz: pinp at 48 kHz), from t = 0
    _z = np.load(amp_s[4:]); _y = _z["pinp"]; _n = int(T * 48000) + 10; _y = np.r_[_y, np.full(max(0, _n - len(_y)), _y[-1])]   # (2026-12-16) past the stop, held: no filesource wrap
    _rec = os.path.join(tempfile.gettempdir(), "sb_rec_%d.txt" % os.getpid())
    np.savetxt(_rec, np.column_stack([np.arange(_n) / 48000.0, _y[:_n]]), fmt="%.10g"); amp = float(np.abs(_y[:_n]).max())
    DRV = (f"AIN %v([pinp]) min\n.model min filesource (file=\"{_rec}\" amploffset=[0] amplscale=[1] timeoffset=0 timescale=1 "
           "timerelative=false amplstep=false)")
else:
    amp = float(amp_s); DRV = f"VIN pinp 0 SIN(0 {amp:g} {freq:g})"
ilim = float(sys.argv[6]) if len(sys.argv) > 6 else 11.5
rl = float(sys.argv[7]) if len(sys.argv) > 7 else None
cl = float(sys.argv[8]) if len(sys.argv) > 8 else None
RAIL = 30.0
EL = ("RPF", "RPG", "CPG", "RZ", "CZ", "VISPK", "LOUT", "RLDC", "ROUT", "RSRE", "LSL1", "LSL2", "RSL2", "RSES", "LSES", "CSES", "RSNS")
SPK = ("RSRE", "LSL1", "LSL2", "RSL2", "RSES", "LSES", "CSES")
t = N.build(dict(D.DEFAULTS), source="pickup", supply="xfmr")
keep = [l for l in t.splitlines() if l.startswith((".include", ".lib", ".model", ".param", ".func"))]
el = [l for l in t.splitlines() if l.split()[:1] and l.split()[0] in EL]; assert len(el) == len(EL)
el = N.swap(el, "^VISPK po spa 0$", "VISPK pox spa 0")
if load.startswith("shortat:"):   # the speaker in place, a 1 mohm short across the jack from T0 (the switch already closed)
    _t0 = float(load.split(":")[1])
    el.append(f"SSHORT spj sk sctl 0 SWSH\n.model SWSH SW(Ron=1m Roff=1e9 Vt=0.5 Vh=0.1)\nVSC sctl 0 PWL(0 0 {_t0:g} 0 {_t0 + 1e-6:g} 1)")
if load.startswith(("plug:", "pull:")):   # (2026-12-16, R7) a quarter-inch plug: its tip crosses the jack's sleeve contact for D, then the
    # speaker is in (plug) or out (pull). The speaker sits behind a series switch (open / closed), the short across the jack for [T0, T0 + D]
    _k, _t0, _du = load.split(":"); _t0, _du = float(_t0), float(_du); _a, _b = (0, 1) if _k == "plug" else (1, 0)
    el = N.swap(el, "^RSRE spj ", "RSRE spq ")
    el.append(f"SSHORT spj sk sctl 0 SWSH\n.model SWSH SW(Ron=1m Roff=1e9 Vt=0.5 Vh=0.1)\n"
              f"VSC sctl 0 PWL(0 0 {_t0:g} 0 {_t0 + 1e-6:g} 1 {_t0 + _du:g} 1 {_t0 + _du + 1e-6:g} 0)\n"
              f"SPLUG spj spq pctl 0 SWSH\nVPC pctl 0 PWL(0 {_a} {_t0 + _du:g} {_a} {_t0 + _du + 1e-6:g} {_b})")
if load == "chassis":   # (2026-12-16, R7) the hot terminal shorted to chassis (ground), bypassing the sense resistor; the speaker in place
    el.append("RCHAS spj 0 1m")
if load == "sleeve":    # (2026-12-16, R7) the sleeve alone earthed (an earthed load box): the sense resistor shorted, no fault current
    el.append("RSLV sk 0 1m")
if load in ("short", "4R", "8R"): el = [l for l in el if not l.startswith(SPK)]
if load == "short": el.append("RSHORT spj sk 1m")
if load == "4R": el.append("RLOAD spj sk 4")
if load == "8R": el.append("RLOAD spj sk 8")
if load == "spk100n": el.append("CCAB spj sk 100n")
sw = D.part_netlist(D.DC_PROTECT, "po", "pox")      # the design's own switch and protection (its delay replaced only when RL / CL are given)
if rl: sw = N.swap(sw, r"^(RPDL \S+ \S+) \S+", rf"\1 {rl:g}")
if cl: sw = N.swap(sw, r"^(CPDL \S+ \S+) \S+", rf"\1 {cl:g}")
PROBE = os.environ.get("SB_PROBE")   # the legs' collectors on a 5 V source instead of the latch's gate: their sink current, the latch never fires
if PROBE: sw = N.Deck(sw).replace("QSD1 sdc ", "QSD1 sdq ").replace("QSD2 sdc ", "QSD2 sdq ") + "VSDQ sdq 0 DC 5\n"
LM = (f"XPA pinp pn po vps vns OPAMPX gbw=8e6 sr=19e6 a0=5.6e5 p2=1.0e6 dhi=1.6 dlo=2.5 ro=0.25 renn=17.5k iq={N.pa_iq():g} vcml=3 vcmh=3 "
      f"rhx=0 rlx=0 isrc={ilim:g} isnk={ilim:g} vmin=20 v0=12")   # (2026-12-17) iq from the models.lib card (was 25m typed here)
SV = "v(po) v(pox) v(spa) v(spj) v(sk) v(zb) v(pdl) v(pdb) v(sdc) v(sshb) v(ssm)" + (" i(VSDQ)" if os.environ.get("SB_PROBE") else "") + " v(xspk.g) v(xspk.s) i(VISPK) i(VPS) i(VNS)"
HAN = ".options reltol=1e-3 abstol=1e-9 vntol=1e-5 chgtol=1e-13 itl4=300 gmin=1e-10 rshunt=1e12 method=gear maxord=2"
step = 2e-6   # (the longest step; every point the solver took is written, 2026-12-24)
PON = os.environ.get("SB_PON")   # power-on: every supply ramps from 0 over 50 ms at t = 0
MUTE = float(os.environ.get("SB_MUTE", "0.4" if PON else "0"))   # the LM3886's mute hold: the + input is held at 0 until MUTE (1 ms ramp)
if MUTE > 0:   # (the real hold releases at 3.1-3.2 s, README "Power cycle"; the switch closes at 0.16-0.24 s)
    DRV = DRV.replace("pinp", "pin0", 1) + f"\nBMUTE pinp 0 V=v(pin0)*min(max((time-{MUTE:g})/1m,0),1)"
def _sup(n, nd, v): return f"{n} {nd} 0 PWL(0 0 50m {v:g})" if PON else f"{n} {nd} 0 DC {v:g}"
lines = keep + el + [LM, _sup("VPS", "vps", RAIL), _sup("VNS", "vns", -RAIL), _sup("VPR", "vpr", RAIL), _sup("VOP1", "vp15", 15), _sup("VOP2", "vn15", -15), DRV, sw,
         "",
         f".save {SV}", HAN, f".tran {step:g} {T:g} 0 {step:g}", ".control", "set filetype=binary", "run",
         f"linearize {' '.join(SV.split())}" if False else "", f"wrdata @D@/out.txt {SV}", ".endc", ".end"]
d = tempfile.mkdtemp(prefix="sb_")
open(f"{d}/x.cir", "w").write("shortbench\n" + "\n".join(lines).replace("@D@", d) + "\n")
with slot.spice_slot(): p = subprocess.run(["nice", "-n", str(max(0, 10 - os.nice(0))), "ngspice", "-b", "x.cir"], cwd=d, capture_output=True, text=True)
import ngcheck   # (2026-12-16) the run counts only if ngspice exited 0, reached the .tran stop and wrote live values
try: ngcheck.check(open(f"{d}/x.cir").read(), p, tag="shortbench", cwd=d)
except RuntimeError as e: print(e); sys.exit(1)
a = np.loadtxt(f"{d}/out.txt"); tt = a[:, 0]; c = {n: a[:, 2 * k + 1] for k, n in enumerate(SV.split())}
shutil.rmtree(d, ignore_errors=True)
if tt[-1] < T * 0.999: print(f"STOPPED EARLY at {tt[-1]:.4f} s")
po, pox, i = c["v(po)"], c["v(pox)"], c["i(VISPK)"]
iout = i + (po - c["v(zb)"]) / D.PA["Zr"] + (po) / 21e3
psup = -RAIL * c["i(VPS)"] + RAIL * c["i(VNS)"]
P = dict(chip=psup - po * iout, switch=(po - pox) * i, zobel=(po - c["v(zb)"]) ** 2 / D.PA["Zr"], rout=(c["v(spa)"] - c["v(spj)"]) ** 2 / D.PA_OUT["R"], coil=(i - (c["v(spa)"] - c["v(spj)"]) / D.PA_OUT["R"]) ** 2 * D.PA_OUT["DCR"])
vgs = c["v(xspk.g)"] - c["v(xspk.s)"]
dt = np.diff(tt, prepend=tt[0])
def integ(x, m): return float(np.sum(x[m] * dt[m]))
on = vgs > 1.0; ed = np.flatnonzero(np.diff(on.astype(int)))
print(f"{case}: load {load}, + input {amp_s} ({amp:.3g} V peak) at {freq:g} Hz (demand {21 * amp:.1f} V), limit {ilim:g} A, delay {rl or D.SPK_DELAY['rl']:g} / {cl or D.SPK_DELAY['cl']:g}, {T:g} s" + (f"; power-on, mute released at {MUTE:g} s" if PON else ""))
print("  switch above VGS 1 V at: " + ", ".join(f"{tt[k + 1]:.4f} {'on' if on[k + 1] else 'off'}" for k in ed[:40]))
st = [k + 1 for k in ed if on[k + 1]]
for n, k0 in enumerate(st):
    k1 = st[n + 1] if n + 1 < len(st) else len(tt) - 1
    m = np.zeros(len(tt), bool); m[k0:k1] = True; per = tt[k1] - tt[k0]
    offk = [k + 1 for k in ed if not on[k + 1] and k + 1 > k0]; ton = (tt[offk[0]] - tt[k0]) if offk else float("nan")
    print(f"  retry {n}: on for {ton * 1e3:7.2f} ms of a {per * 1e3:7.1f} ms period; peak current {np.abs(i[m]).max():5.2f} A; energy / mean power: " +
          "; ".join(f"{nm} {integ(x, m):.3f} J / {integ(x, m) / per:.2f} W" for nm, x in P.items()) + f"; switch peak {P['switch'][m].max():.0f} W")
os.makedirs(OUT, exist_ok=True)
np.savez_compressed(os.path.join(OUT, f"sb_{case}.npz"), t=tt, vgs=vgs, po=po, pox=pox, s=c["v(xspk.s)"], i=i,
                    pdl=c["v(pdl)"], chip=P["chip"], sw=P["switch"])
if PROBE:
    iq = -c["i(VSDQ)"]; mm = tt > MUTE; tq = tt[mm]; iq = iq[mm]; dq = np.diff(tq, prepend=tq[0])
    over = iq > 6e-6; best = cur = 0.0
    for j in range(1, len(tq)):
        cur = cur + dq[j] if over[j] else 0.0; best = max(best, cur)
    cq = np.cumsum(iq * dq); w = [cq[min(len(cq) - 1, np.searchsorted(tq, x + 0.1))] - cq[k] for k, x in enumerate(tq) if x + 0.1 <= tq[-1]][::50]
    print(f"  legs' sink after the mute: peak {iq.max() * 1e6:.1f} uA, mean {np.sum(iq * dq) / (tq[-1] - tq[0]) * 1e6:.2f} uA, longest stretch over 6 uA {best * 1e3:.3f} ms, "
          f"most charge in any 100 ms {max(w) * 1e9 if w else 0:.1f} nC")
m = tt > 0; print("  whole run mean power: " + "; ".join(f"{nm} {integ(x, m) / tt[-1]:.2f} W" for nm, x in P.items()) + f"; peak |I| {np.abs(i).max():.2f} A")
