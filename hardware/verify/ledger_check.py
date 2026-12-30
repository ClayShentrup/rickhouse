"""LEDGER.md's rows that name a part value, a protection or a limit, read from the tree again (SPDX-License-Identifier: AGPL-3.0-or-later), 2026-12-24.
Each row: the ruling's id, what the circuit's constants or a card or a script hold, what the ruling says, and the words the parts list must have on the same section's line. A ruling that is in
the text but not in the circuit, or the other way round, fails here. It says that a value is in, not that a run with it passes.
    ledger_check.py"""
import os, re, sys
HERE = os.path.dirname(os.path.abspath(__file__)); H = os.path.dirname(HERE); sys.path[:0] = [os.path.join(H, "spice"), os.path.join(os.path.dirname(H), "tools")]
import design as D, netlist as N
rd = lambda p: open(os.path.join(H, p)).read()
README, LIB, MAC, SW, SD, MB = rd("README.md"), rd("spice/models.lib"), rd("spice/opamp_macro.lib"), rd("spice/speaker_switch.py"), rd("spice/short_detect.py"), rd("spice/mute_block.py")
PL = {l.split("|")[1].strip(): l for l in README.splitlines() if l.startswith("| ") and l.count("|") == 3}
def card(n):
    m = re.search(rf"^\.model {n} \w+ ?\((.*?)\)", LIB, re.M); return dict((k.upper(), v) for k, v in re.findall(r"(\w+)=([-+.\w]+)", m.group(1)))
def sub(n): return re.search(rf"^\.subckt {n} .*?^\.ends", LIB, re.M | re.S).group(0)
T = N.build({}, supply="dc", source="jack"); L = {l.split()[0]: l for l in T.splitlines() if l.split()}
a0 = lambda n: float(re.search(r"a0=([\d.e]+)", sub(n)).group(1))
grep = lambda p, s: s in rd(p)
R = [   # id, found, wanted, parts-list line, words on it
    ("R1211.1 Clip strings", {k: D.CLIPL[k] for k in ("n_cu", "n_cu_si", "n_cd", "n_cd_si")}, dict(n_cu=1, n_cu_si=2, n_cd=1, n_cd_si=0), "Clip", ["feedback strings 1 + 1, first ceiling 2 + 2, second ceiling 2 + 3"]),
    ("R1211.4 Clip drive", [round(a, 1) for _, a in D.clip_steps()], [0.0, 2.5, 5.1, 7.5, 7.9, 7.7, 7.0, 5.8, 4.4, 3.3, 2.4, 1.8], "Clip", ["232 (11), 88.7 (10), 6.81 (1), 130 (9), 205 (8), 127 (2), 169 (7), 284 (6), 140 (3), 45.3 (5), 60.4 (4)"]),
    ("R1212.1 Clip LED card", [card("TLHR5400")[k] for k in ("CJO", "TT")], ["50p", "90n"], "Clip", ["TLHR5400"]),
    ("R1212.2 share stage", [D.CLIPS["R0"], D.CLIPS["R0s"]], [3320, 1000], "Clip", ["3.32k (R0", "1.00k (R0s"]),
    ("R1214.4 blocking caps", [D.CLIPS["Cgl"], D.CLIPS["Cdv"], D.CLIPS["Cpad"], D.GAIN_CIN, D.SHADE["Cin"], D.MIX["Cin"], D.MASTER_CIN], [22e-6, 2.2e-6, 50e-6, 220e-6, 1e-6, 4.7e-6, 220e-6], "Mix, Master", ["4.7 uF / 63 V", "220 uF / 25 V"]),
    ("R1215.6 input block", [D.IN[k] for k in ("Rbias", "Rpi", "Cin", "Cpi", "Cc", "Rjack")], [2.2e6, 390, 33e-12, 15e-12, 100e-9, 1.82e6], "Input, Q1", ["1.82M", "33 pF C0G", "15 pF C0G", "2.2M", "390 Ohm (RPI)"]),
    ("#181 input: RJS and the guard's stop", [L["RJS"].split()[1:], L["DGZ2"].split()[1:], L["DGZ1"].split()[1:]], [["jk", "jc", "100"], ["0", "gz", "BZX84C10"], ["grd", "gz", "D1N4148"]], "Input, Q1", ["100 Ohm pulse-proof (RJS", "BZX84C10"]),
    ("R1215.12, R1215.25 Q2's follower", [D.Q2_F["part"], D.Q2_F["Rg"], D.Q2_DRIVE], ["OPA1655", 100, "follower"], "Gain, Q2", ["OPA1655 (Q2's gate follower), 100 Ohm"]),
    ("R1215.16 CJO", [L[k].split()[3] for k in ("CJO", "RJT", "RJB")], ["1e-07", "301000", "100000"], "Clip", ["100 nF polypropylene film (the pair's drain", "301k, 100k"]),
    ("R1215.17 films with DC", None, None, "Infrasonic stage", ["330 nF polypropylene (CO4)", "820 nF polypropylene (CPH2)"]),
    ("R1215.19 B1", D.B1_PART, "OPA1655", "Tone stack", ["OPA1655 (follower)"]),
    ("R1215.20 B3's tap", [round(D.STAG["Rb"] / (D.STAG["Rb"] + D.STAG["Rt"]), 3), round(1 + D.STAG["Rf"] / D.STAG["Rg"], 3)], [0.611, 1.464], "Gain, Q2", ["18.7k / 29.4k", "x 1.464: 4.64k, 10.0k"]),
    ("R1215.31 infrasonic stage", [D.PAHP[k] for k in ("C1", "C2", "R1", "part")], [330e-9, 820e-9, 3090, "OPA2140"], "Infrasonic stage", ["3.09k (RPH1)", "OPA2140"]),
    ("R1215.34 reverb", [D.REV[k] for k in ("Chp", "Rhp1", "Rhp2", "Rdrv", "rr_part")] + [D.TANK["Rin"]], [10e-9, 68100, 158000, 47, "OPA1655", 58], "Reverb", ["10 nF x 2, 68.1k, 158k", "+ 47 Ohm", "OPA1655 (recovery"]),
    ("R1216.5 power amp's input", [D.PA_IN_STAGED["Rin_ser"], D.PA_IN_STAGED["Cin"]], [20000, 68e-12], "Infrasonic stage", ["20k (RPAI) with 68 pF C0G"]),
    ("R1216.9a output coil", [D.PA_OUT["L"], D.PA_OUT["DCR"], D.PA_OUT["R"]], [30e-6, 0.040, 10], "Power amp", ["0.030 mH, 0.040 Ohm", "29-33 uH, 0.035-0.050 Ohm", "10 Ohm 5 W across it"]),
    ("R1216.9c shelf", [D.PAHP_SHELF_STAGED[k] for k in ("Rf", "Rg", "C")], [604, 51100, 1.2e-9], "Infrasonic stage", ["51.1k 1 % (RPHG) + 1.2 nF"]),
    ("R1216.9f sense resistor", [l.split()[3] for k, l in L.items() if k == "RSNS"] or None, None, "Power amp", ["0.22 Ohm 10 W 1 % non-inductive (sense"]),
    ("R1216.20b rectifier card", [float(card("D1N4007")[k]) for k in ("CJO", "TT")], [1e-11, 1e-7], None, []),
    ("#188 LM3886's supply current", [re.search(r"iq=(\w+)", sub(n)).group(1) for n in ("LM3886", "LM3886_IQMAX")], ["50m", "85m"], "Power amp", ["LM3886T (", "mica", "insulating bush"]),
    ("#201 open-loop gain, dB", [round(20 * __import__("math").log10(a0(n))) for n in ("OPA2140", "OPA1655", "OPA2134", "LM3886")], [126, 154, 120, 115], None, []),
    ("#193 family macro", __import__("hashlib").sha256(MAC.encode()).hexdigest()[:8], "8562de12", None, []),
    ("#195 family supply checker", __import__("hashlib").sha256(rd("verify/macro_supply_family.py").encode()).hexdigest()[:8], "02758add", None, []),
    ("#197b regulator dividers", [D.REG_ADJ["r1"], D.REG_ADJ["r2p"], D.REG_ADJ["r2n"]], [240, 2610, 2610], "Supply", ["LM317 / LM337"]),
    ("#200 mute's reference and comparator", ["LM4050" in MB, "LM393" in MB], [True, True], "Mute hold", ["LM4050", "LM393B"]),
    ("#183, 12-25 protection transistors", [D.PROT["npn"], D.PROT["pnp"], D.PROT["rl"], D.PROT["cl"], D.PROT["rb"], D.PROT["rldk"]], ["BC846B", "BC856B", 243e3, 3.9e-6, 221e3, 47e3], "Speaker protection", ["BC846B", "243k (RPDL)", "3.9 uF / 63 V film (CPDL)", "221k (RPDB)", "47k LED shunt (RLDK)"]),
    ("12-23 detector filter", [D.PROT["rf"], D.PROT["cf"]], [22e3, 47e-6], "Speaker protection", ["22k, 47 uF / 50 V bipolar"]),
    ("12-23 power-on hold", [D.PROT["hold"][k] for k in ("R", "C", "Rbe")], [1e6, 0.47e-6, 270e3], "Speaker protection", ["0.47 uF / 63 V film (CHD), 1M (RHD), 270k (RHDE)"]),
    ("12-25 latch", [D.PROT[k] for k in ("rsm", "rbld", "rshb", "csm", "rscb")], [280e3, 40.2e3, 48.7e3, 10e-6, 392e3], "Speaker protection", ["392k (RSCB), 280k (RSM), 48.7k (RSHB), 40.2k (RBLD)", "10 uF / 100 V (UKL2A100MPD, CSM)"]),
    ("12-23 tails", [D.TAIL["drv"], D.TAIL["clip"]], [(36800, 562, 100e-6), (55200, 787, 100e-6)], "Power driver", ["36.8k, 562 Ohm, 100 uF / 25 V"]),
    ("12-27 Q2's bias", [D.Q2_TRIM["tc"][k] for k in ("Rs_b", "Cs_b", "Rpull", "D")] + [D.Q2_TRIM[k] for k in ("Rout", "part", "ref", "Rref", "Rfix", "Rw", "Rin", "Cm", "Cin", "vd")], [6040, 3.9e-6, 15000, "D1N4148", 150, "OPA4140", 10, 2490, 54900, 10000, 20000, 1e-6, 1e-6, 11.3], "Gain, Q2", ["3.9 uF / 63 V polyester film, 10 % (CS2B)", "6.04k, 1N4148, 15k", "trimmer 10k 25-turn", "LM4040-10", "54.9k, 10.0k, 20.0k", "150 Ohm (the follower's output)"]),
    ("12-27 Q2's stage", [D.Q2[k] for k in ("Rleak", "Rd", "Rs_a", "Cc")], [180e3, 82e3, 590, 47e-9], "Gain, Q2", ["47 nF, 180k", "82k, 590 Ohm"]),
    ("#124 the offset trimmer", [D.OFFSET_NULL["R"], D.OFFSET_NULL["Rw"]], [100e3, 10e6], "Power amp", ["3296W-1-104", "10M"]),
    ("12-23 offsets", [D.OFFSET[k] for k in ("pa", "ph", "ib", "ios")], [10e-3, 0.22e-3, 1e-6, 0.2e-6], None, []),
    ("R1215.33 dip limit", "1.15" in rd("verify/tpic.py"), True, None, []),
    ("R1216.18 runs must end cleanly", ["ngcheck.check(" in rd("verify/spice.py"), os.path.exists(os.path.join(os.path.dirname(H), "tools", "ngcheck.py"))], [True, True], None, []),
    ("#210a ride-through", [w in rd("verify/ridethrough.py") for w in ("IQMAX", "6.4")], [True, True], None, []),
    ("#124 the switch's MOSFET (R186 family block)", ["CSD19536" in SW, "SMCJ33CA" in SW, "RGX" in SW], [True, True, True], "Speaker protection", ["CSD19536KCS", "SMCJ33CA", "0.47 uF / 63 V film (CGX)"]),
    ("#76 RDUMMY (R186 family block)", re.search(r"^RDUMMY .* (\w+)$", SW, re.M).group(1), "10Meg", None, []),
]
def close(a, b):
    if isinstance(a, (int, float)) and isinstance(b, (int, float)) and not isinstance(a, bool): return abs(a - b) <= 1e-6 * max(abs(a), abs(b), 1e-30)
    if isinstance(a, (list, tuple)) and isinstance(b, (list, tuple)): return len(a) == len(b) and all(close(x, y) for x, y in zip(a, b))
    return a == b
if __name__ == "__main__":
    bad = 0
    for i, got, want, sec, words in R:
        e = [] if want is None or close(got, want) else [f"the tree has {got}, the ruling {want}"]
        if sec: e += [f"parts list, {sec}: no '{w}'" for w in words if w not in PL.get(sec, "")]
        bad += bool(e); print(f"  {i:55s} {'ok  ' + str(got)[:120] if not e else 'FAIL ' + '; '.join(e)}")
    print(f"ledger_check: {'FAIL' if bad else 'PASS'}, {bad} of {len(R)} rows"); sys.exit(1 if bad else 0)
