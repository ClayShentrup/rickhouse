"""Every netlist element the engine has no counterpart for, with the reason and its size at the speaker in dB (SPDX-License-Identifier: AGPL-3.0-or-later).
The list is made from the deck: a new element that is neither used by the engine nor explained below fails the run. The sizes come from ngspice's small-signal
response, 20 Hz to 20 kHz, at three settings: the deck as it is against the deck without the element (open, or shorted where the engine shorts it).
    left_out.py            the list with sizes
    left_out.py --list     the check of the list alone, no ngspice"""
import glob, os, re, sys, tempfile, numpy as np
R = os.environ.get("RH_TREE") or os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path[:0] = [os.path.join(R, "tools"), os.path.join(R, "hardware"), os.path.join(R, "hardware", "spice"), os.path.join(R, "hardware", "verify")]
import netlist as N, gen_engine_values as G
# the engine has these under another name: by the model's card, by a knob's law, or by a generated table
MODELLED = {r"XJQ.*": "J201 card", r"X(S1S|RR|PA)": "op-amp card with its bandwidth", r"VJACK|VTK": "the input and the tank's output", r"D(B\d|S1.*|FW\d|ENV|VCC|DP\d)": "diode card",
            r"R(GAIN[12]|TRB|SHD|REV1|MST[12])[AB]|RBAS|RDP[AB]|RREV2": "knob law", r"VT[AB]": "mains (kMainsPeak, kMainsHz)", r"RWB": "RWA, the other half of the winding"}
# left out: how the engine treats it (open or short), why
OUT = {}
def out(names, how, why):
    for n in names.split(): OUT[n] = (how, why)
out("RADJP1 RADJP2 RADJN1 RADJN2", "none", "sets the regulators' voltage: the engine has the 15 V rails as constants, the dividers' current is in IREGP / IREGN")
out("CJTP DJTA DJTB RJTAP CJTAP", "none", "the housekeeping supply's doubler: the engine takes its current (IREGJ) straight from the reservoirs")
out("CRESN CLOCN", "none", "the negative reservoir and its bypass equal the positive ones (CRESP, CLOCP), which the engine uses for both (gen_engine_values.py checks it)")
out("RSAGP RSAGN", "short", "1 milliohm current meters of the deck")
out("RJK CJK", "open", "across the jack, which is driven by the guitar's own voltage")
out("CBPI", "open", "the rest of the jack's input capacitance, behind RPI")
out("CG2F", "open", "10 pF at the input of Q2's gate follower, for its loop")
out("CB3F CSHF CMXF CMKF CPHF CVCF CFW1", "open", "22 pF across an op-amp's feedback resistor, for its loop: it acts far above the audio band")
out("CBGF", "open", "220 pF from the output of Clip's follower to its inverting input, for its loop into the lead to the switch")
out("RBGO RBGF", "short", "the same follower's output and feedback resistors: RBGO is inside its loop, no current flows in RBGF")
out("RS1BO", "short", "47 ohm at the output of Clip's drive op-amp, inside its loop: the loop makes up for it as long as the op-amp stays inside its swing, which it does")
out("RPI RGD", "short", "input protection's series resistors: no current flows in them")
out("DPI1 DPI2 DG1 DG2 DGR1 DGR2 DGZ1 DGZ2", "open", "input protection: conducts only beyond the rails")
out("RS3A RS3B", "short", "1 milliohm current meters of the deck")
out("RFW2 RFW4", "none", "Shade's rectifier: RFW2 = RFW1 and RFW4 = RFW3 / 2 make it exactly symmetrical, as the engine computes it (gen_engine_values.py checks both)")
out("VISND VISPK", "none", "0 V current meters of the deck")
out("CDP3 CDPS1 CDPS2 CDPS3 CDPS4", "open", "picofarads around the peak detector of Sag, whose time constants are milliseconds")
BIAS = "RS2B CQ2B XQ2C DQ2K RQ2K CQ2K RQ2R XQ2R RTQ2A RTQ2B RTQ2F RTQ2W RTQ2V CTQ2".split()   # taken out as one group, with a fixed voltage at the follower's output in its place
out(" ".join(BIAS), "bias", "J2's bias: its follower hears no signal, so the engine has the follower's output as a fixed voltage (kQ2Bias, from the deck's operating point); the figure is the whole group's")
for n in "BI B1 B2 B2F BG PH EB".split(): OUT["X" + n] = ("ideal", "follower far inside its bandwidth: ideal in the engine")
for n in "B3 S1A S1B S1M BP SH FW1 FW2 VC RD MX MK DPA DPB DPC".split(): OUT["X" + n] = ("ideal", "gain stage: ideal bandwidth in the engine; its output's limits are kept where the signal can reach them")
NOSIZE = {n: w for ns, w in (("CRESN CLOCN RFW2 RFW4", "the engine has it, as its twin"), ("VISND VISPK", "0 V, nothing to take out"), ("RADJP1 RADJP2 RADJN1 RADJN2", "not in the small-signal deck"),
                             ("CJTP DJTA DJTB RJTAP CJTAP", "not in the small-signal deck")) for n in ns.split()}   # (every "none" above says here why it has no figure)
SET = {"defaults": {}, "lead": dict(gain=9, treble=6, bass=4, shade=5, clip=3, sag=3, master=4), "all at 10": dict(gain=10, treble=10, bass=10, shade=10, clip=11, sag=10, master=10, reverb=10)}
def the_list():
    src = "".join(open(f).read() for f in glob.glob(os.path.join(R, "source", "dsp", "*.h")) if "Values" not in f); el = {}
    for kn in SET.values(): el.update(G.elements(kn))
    left = [n for n in el if not re.search(rf"\bv::{n}\b", src) and not any(re.fullmatch(p, n) for p in MODELLED)]
    return el, left, [n for n in left if n not in OUT], [n for n in OUT if n not in left]
G_BIAS = re.search(r"kQ2Bias = ([-+0-9.e]+)", open(os.path.join(R, "source", "dsp", "RickhouseValues.h")).read()).group(1)
def without(deck, names):
    o = []; names = set(names)
    if names & set(BIAS): names |= set(BIAS)
    for l in deck.splitlines():
        n = l.split()[0] if l.split() else ""
        if n in names:
            how = OUT[n][0]
            if how in ("open", "bias"): continue
            if how == "ideal": t = l.split(); l = f"E{n} {t[3]} 0 {t[1]} {t[2]} 1e6"
            if how == "short": t = l.split(); l = f"{t[0]} {t[1]} {t[2]} 1u"
        o.append(l)
    if names & set(BIAS): o.append(f"VQ2BIAS q2e 0 {G_BIAS}")   # (not first: a deck's first line is its title)
    return "\n".join(o) + "\n"
if __name__ == "__main__":
    el, left, new, gone = the_list(); print(f"{len(el)} elements in the deck, {len(left)} left out, unexplained: {new or 'none'}, explained but not left out: {gone or 'none'}")
    assert {n for n in OUT if OUT[n][0] == "none"} == set(NOSIZE)
    if new or gone: sys.exit(1)
    if "--list" in sys.argv: sys.exit(0)
    from spice import run, wr
    f0 = lambda t: None
    def resp(kn, names):
        t = without(N.build(kn, source="jack", supply="dc"), names) + ".ac dec 12 20 20k\n.control\nrun\nwrdata @D@/ac.txt vdb(spj)\n.endc\n.end\n"; d, _ = run(t, "left"); y = wr(d + "/ac.txt", 1)[1][0]
        import shutil; shutil.rmtree(d, ignore_errors=True); return y
    act = [n for n in left if OUT[n][0] != "none"]; size = {n: [] for n in act}; tot = []
    for s, kn in SET.items():
        a = resp(kn, []); dc = {l.split()[0] for l in N.build(kn, source="jack", supply="dc").splitlines() if l.strip()}
        for n in act: size[n].append(np.abs(resp(kn, [n]) - a).max() if n in dc else np.nan)
        tot.append(np.abs(resp(kn, act) - a).max())
    print(f"{'element':8s} {'engine':6s} " + " ".join(f"{s:>10s}" for s in SET) + "   (largest change at the speaker, dB)")
    for n in left: print(f"{n:8s} {OUT[n][0]:6s} " + (" ".join(f"{v:10.4f}" for v in size[n]) if n in size else f"{'no size: ' + NOSIZE[n]:32s}") + "   " + OUT[n][1])
    print("all of them together: " + ", ".join(f"{s} {v:.4f} dB" for s, v in zip(SET, tot)))
