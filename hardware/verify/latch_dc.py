"""(2026-12-16) the short detector's latch alone (short_detect.py QSH / QSC / CSM): the design's delay, its
Darlington and a stand-in LED load (1.5k from vp), the reservoir ramped up over 50 ms and held, a 50 ohm, 5 ms pull on sdc (the legs, saturated) at
1.0 s, then the reservoir ramped down to 0 from 1.5 to 2.5 s and back up from 3.0 s (the next power-on, no trigger). Per temperature
and QSH / QSC beta (the card's typical, BF 350, and 180, under the sheet's minimum of 200 at 2 mA): pdl at 0.99 s; CSM when pdl crosses 0.65 V at power-on (the
race: QSH must still be dark); pdl and the LED node 0.4 s after the trigger (latched: pdl near 0, lk = vp, dark); pdl 0.4 s into
the second power-on (released: the delay runs again).
KEPT CHECK (2026-12-16, the design review; moved from the work area 2026-12-16), with shortbench.py and soa.py: rerun when the switch
block, the sense resistor, the coil or the delay changes. Its parts are the design's own (design.DC_PROTECT).
    python hardware/verify/latch_dc.py          (prints one row per temperature, beta and reservoir; writes nothing)"""
import os, sys, subprocess, re, tempfile
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "spice"))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "tools"))
import design as D, ngcheck
B = D.part_netlist(D.DC_PROTECT, "po", "pox"); g = lambda n: re.search(rf"^{n} .*$", B, re.M).group(0).replace("vpr", "vp"); npn = D.PROT_MODELS.split("\n")[0]; KEEP = ("RSDC", "QSH", "QSC", "RSCB", "RSHB", "RSM", "CSM", "RBLD", "DSM")
lat = "\n".join(g(n) for n in KEEP) + "\n"
bad = 0   # (2026-12-23: judged, not only printed: latched, released at the next power-on, and no latch at power-on)
for temp in (0, 27, 70):
    for bf in (350, 180):
        for vp in (24.0, 30.0):
            net = f"""latch
.include {os.path.join(os.path.dirname(D.__file__), 'models.lib')}
{npn}
{npn.replace('BC846B', 'QLAT').replace('Bf=350', f'Bf={bf}')}
VP vp 0 PWL(0 0 50m {vp} 1.5 {vp} 2.5 0 3.0 0 3.05 {vp})
{chr(10).join(g(n) for n in ('RPDL', 'CPDL', 'RPDB', 'QPDR', 'QPDS', 'RPDE'))}
RLK vp lk 1.5k
STRIG sdc 0 trg 0 SWT
.model SWT SW(Ron=50 Roff=1e10 Vt=0.5 Vh=0.1)
VTRG trg 0 PULSE(0 1 1.0 1u 1u 5m 10)
{lat.replace(' BC846B', ' QLAT')}
.options temp={temp}
.tran 1m 3.5 0 0.2m
.control
run
meas tran pdl_before find v(pdl) at=0.99
meas tran csm_race find v(ssm) when v(pdl)=0.65 rise=1
meas tran pdl_latched find v(pdl) at=1.4
meas tran lk_latched find v(lk) at=1.4
meas tran pdl_next find v(pdl) at=3.45
meas tran lk_next find v(lk) at=3.45
.endc
.end
"""
            d = tempfile.mkdtemp(prefix="latch_"); open(d + "/l.cir", "w").write(net)
            p = subprocess.run(["nice", "-n", str(max(0, 10 - os.nice(0))), "ngspice", "-b", "l.cir"], cwd=d, capture_output=True, text=True)
            ngcheck.check(net, p, tag=f"latch {temp} C beta {bf:g} {vp:g} V", cwd=d)   # (exit 0, no error, not every value constant)
            v = {k: float(x) for k, x in re.findall(r"^(\w+)\s+=\s+([-\d.e+]+)", p.stdout, re.M)}
            ok = v["pdl_latched"] < 0.1 and v["lk_latched"] > 0.99 * vp and v["pdl_next"] > 3 and v["csm_race"] < 0.45; bad += not ok
            print(f"{temp:3d} C, beta {bf:5.1f}, reservoir {vp:4.1f} V: " + ", ".join(f"{k} {v.get(k, float('nan')):.3f}" for k in
                  ("pdl_before", "csm_race", "pdl_latched", "lk_latched", "pdl_next", "lk_next")) + ("" if ok else "  FAIL"), flush=True)
# (2026-12-23) the hold: latched at 1.0 s at 24 V (low mains, the weakest drive), then an extra current into pdl, 20 uA more every 10 ms from 1.2 s; the margin is what
# QSH sinks before pdl passes 0.65 V, over the feed the delay resistor alone gives it. At least 4 (the first latch's 4.4 was taken as a firm hold).
rpdl = D.PROT["rl"]
for temp in (0, 27, 70):
    for bf in (350, 180):
        net = f"""latch hold
.include {os.path.join(os.path.dirname(D.__file__), 'models.lib')}
{npn}
{npn.replace('BC846B', 'QLAT').replace('Bf=350', f'Bf={bf}')}
VP vp 0 PWL(0 0 50m 24)
{chr(10).join(g(n) for n in ('RPDL', 'CPDL', 'RPDB', 'QPDR', 'QPDS', 'RPDE'))}
RLK vp lk 1.5k
STRIG sdc 0 trg 0 SWT
.model SWT SW(Ron=50 Roff=1e10 Vt=0.5 Vh=0.1)
VTRG trg 0 PULSE(0 1 1.0 1u 1u 5m 10)
BIH vp pdl I=(time>1.2 ? 20u*floor((time-1.2)/0.01) : 0)
{lat.replace(' BC846B', ' QLAT')}
.options temp={temp}
.tran 1m 10 0 0.2m
.control
run
meas tran t_go when v(pdl)=0.65 rise=1 from=1.2
.endc
.end
"""
        d = tempfile.mkdtemp(prefix="latch_"); open(d + "/l.cir", "w").write(net)
        p = subprocess.run(["nice", "-n", str(max(0, 10 - os.nice(0))), "ngspice", "-b", "l.cir"], cwd=d, capture_output=True, text=True)
        ngcheck.check(net, p, tag=f"latch hold {temp} C beta {bf:g}", cwd=d)
        if p.returncode: raise SystemExit(f"ngspice failed: {p.stdout[-400:]}{p.stderr[-400:]}")
        m = re.search(r"^t_go\s+=\s+([-\d.e+]+)", p.stdout, re.M); feed = 24 / rpdl; extra = (float(m[1]) - 1.2) / 0.01 * 20e-6 if m else 380 * 20e-6; k = 1 + extra / feed; bad += k < 4
        print(f"{temp:3d} C, beta {bf}: the latch holds against {'' if m else 'more than '}{1e6 * extra:.0f} uA beyond the delay's own {1e6 * feed:.0f} uA, {k:.1f} times" + ("  FAIL" if k < 4 else ""), flush=True)
print("latch_dc:", "FAIL" if bad else "PASS"); sys.exit(1 if bad else 0)
