"""The protection at 70 C (SPDX-License-Identifier: AGPL-3.0-or-later), 2026-12-23: the family's leakage check (offstate.py, leak.py) on this amp's mute hold, mute by rail
level, speaker switch and detectors, on the registered DC deck (spice/power.py protection()). Every sheet-maximum leakage at 70 C at once: each transistor that must
be off carries under 1 % of its on-current and its base moves 0.2 V at most; no base is open. Then what the leakage does to the levels that matter, with the
capacitors' own leakage added, film and electrolytic, every one of the deck (clip_turn.py caps()): pin 8's current (un-muted from 0.5 mA by the sheet) and the switch's LED current, at 108, 120 and 132 V mains.
    offstate_rh.py"""
import os, re, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from spice import run, N, D
import ngrun, leak, power as PW, offstate, hotparts, clip_turn, speaker_switch as SW, numpy as np
T = 70.0; TOLD = {}      # TOLD: the capacitors' line, printed once
def levels(state, mains, leaky, beta=None):
    os.environ["RH_SWSMOOTH"] = "1"      # (the switch block's smooth turn-off model: the reference card stalls the transient)
    try: t = PW.protection(state, mains, seed=True); a = []
    finally: del os.environ["RH_SWSMOOTH"]
    if leaky:
        q = re.findall(r"^(Q\w+) (\S+) (\S+) (\S+) (\S+)$", t, re.M); pol = dict(re.findall(r"^\.model (\S+) (NPN|PNP)", open(N.MODELS).read() + t, re.M | re.I))
        hotparts.require(t, N.MODELS)      # (2026-12-25) stops if a part has neither a figure nor a reason
        for n, c, b, e, m in q:
            i = leak.leak_amps(m, "sheet70"); c, b = (c, b) if pol[m].upper() == "NPN" else (b, c); a.append(f"IOSLK_{n} {c} {b} DC {i:.4g}")
        for n, k, m in re.findall(r"^(D\w+) (\S+ \S+) (\S+)$", t, re.M): ak = k.split(); a.append(f"IOSLK_{n} {ak[1]} {ak[0]} DC {leak.leak_amps(m, 'sheet70'):.4g}") if m in ("D1N4007", "D1N4148") else None
        for n, p, i_, o_ in re.findall(r"^(XMB[PN]) (\S+) (\S+) \S+ \S+ (\S+) MB393$", t, re.M): a += [f"IOSLK_{n} {o_} vn15 DC {leak.leak_amps('MB393', 'sheet70'):.4g}"]
        assert len(re.findall(r"^DTA a t1 ", t, re.M)) == 1
        t = t.replace("DTA a t1 ", "ILKDA a s DC {0:.4g}\nILKDB b s DC {0:.4g}\nILKG g s DC {1:.4g}\nILKT a b DC {2:.4g}\nDTA a t1 ".format(leak.leak_amps("CSD19536", "sheet70"), 2 * leak.leak_amps("CSD19536-G", "sheet70"), leak.leak_amps("SMCJ33CA", "sheet70")))
        cp, out = clip_turn.caps(t); a += [f"RLKC_{c} {x[2]} {x[3]} {x[1]:.5g}" for c, x in cp.items()]; TOLD[clip_turn.told(cp, out)] = 1      # every capacitor of the deck
    t = t.replace("RFX1 sshb 0 1m", "SFX1 sshb 0 fx 0 SWFX\n.model SWFX SW(Ron=1m Roff=1e12 Vt=0.5 Vh=0.1)\nVFXC fx 0 PWL(0 1 0.1 1 0.101 0)"); assert "SFX1" in t
    # the latch is let go at 0.1 s: ten seconds later the amp must still be playing (its other state at rest is latched, the LED dark), with every leakage at once
    o = run(t + "\n".join(a) + f"\n.temp {T if leaky else 25}\n.options method=gear abstol=1e-10\n.tran 10m 10 0 5m\n.control\nrun\n" + "\n".join(f"meas tran {k} find {v} at=9.99" for k, v in MEAS.items()) + "\n.endc\n.end\n", "ofs")[1]
    r = {k: float(v) for k, v in re.findall(r"^(\w+)\s+=\s+(\S+)", o, re.M)}; return {v: r[k] for k, v in MEAS.items()}
def gates(iled):
    """the speaker switch's gate voltage at 70 C with both MOSFETs' gate leakage at its maximum, by hand: the VOM1271's lowest output (speaker_switch.py: ISC 6 of 15 uA, falling 0.45 % a degree; VOC at its minimum), a string of
    diodes behind a current. (The card isn't used here: ngspice raises its voltage with temperature, the sheet's Fig. 4 lowers it.)"""
    isc = 1.5e-3 * iled * SW.ISC_MIN_OVER_TYP * (1 - 0.0045 * (T - 25)); i = 2 * leak.leak_amps("CSD19536-G", "sheet70"); return SW.voc(iled, T, True) + 22.5173 * 8.617e-5 * (273.15 + T) * np.log(max(1 - i / isc, 1e-9))
MEAS = dict(im8="i(vm8)", iled="i(vled)", vmc="v(mc)", vpdl="v(pdl)", vpdb="v(pdb)", vmn="v(mn)", vvpr="v(vpr)")
if __name__ == "__main__":
    d = tempfile.mkdtemp(prefix="offstate_"); st = {}
    for s in ("play", "start", "latched"): st[s] = os.path.join(d, s + ".cir"); open(st[s], "w").write(PW.protection(s) + ".end\n")
    bad = offstate.check(st, leak, "sheet70", ngrun)
    for m in (0.9, 1.0, 1.1):
        a, b = levels("play", m, False), levels("play", m, True)
        print(f"mains x{m:g}: pin 8 {1e3 * a['i(vm8)']:.3f} mA at 25 C, {1e3 * b['i(vm8)']:.3f} at 70 C with every leakage (0.5 needed); LED {1e3 * a['i(vled)']:.1f} / {1e3 * b['i(vled)']:.1f} mA; mc {a['v(mc)']:.1f} / {b['v(mc)']:.1f} V of {a['v(mn)']:.1f}; pdl {a['v(pdl)']:.1f} / {b['v(pdl)']:.1f} V; the speaker switch's gates {gates(b['i(vled)']):.1f} V hot (4.5 needed)")
        bad = bad or b["i(vm8)"] < 0.5e-3 or b["i(vled)"] < 10e-3 or gates(b["i(vled)"]) < 4.5
    print("\n".join(TOLD))
    print("offstate_rh:", "FAIL" if bad else "PASS"); sys.exit(1 if bad else 0)
