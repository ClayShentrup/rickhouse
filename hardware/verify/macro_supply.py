"""(2026-12-17, the design review's ruling after Hanwell's finding) the supply-pin check for every macro Rickhouse's power decks use,
through the family's checker (macro_supply_family.py: UH-20's macro_supply.py, copied unedited; its sheet curves iq_vs_supply.txt,
read by UH-20 from the rendered sheets, copied unedited). Per part: dead, half the sheet's minimum supply, crossed by 1 V (inputs
through 10M; a restoring junction current is reported, not counted) and nominal; the output funded by the rails only; the
quiescent current against the sheet's curve within 8 % of nominal; and powered equivalence with the 2026-12-16 macro (2 mV).
Rickhouse's parts are given to the checker here at run time (the checker is not edited): its own cards by name, the LM3886's
maximum corner, and spice/power.py's LM3886P (its under-voltage input driven from its own pins, as spice/power.py drives it).
    macro_supply.py [models.lib]        exit 1 on any FAIL"""
import os, re, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); sys.path.insert(0, os.path.dirname(HERE))
import macro_supply_family as F
LIB = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else os.path.join(os.path.dirname(HERE), "spice", "models.lib")
REF = os.path.join(os.path.dirname(HERE), "spice", "ref", "models_20261216.lib")
def lm3886p():
    import netlist as _N
    src = open(os.path.join(os.path.dirname(HERE), "spice", "power.py")).read()
    t = re.search(r'LM3886P = """(.*?)"""', src, re.S).group(1)
    card = re.search(r"^\.subckt LM3886 inp inn out vcc vee\n(.*?)^\.ends", open(LIB).read(), re.S | re.M).group(1)
    return t.replace("@IQ@", re.search(r"\biq=(\S+)", card).group(1)).replace("@Q@", _N.pa_qline("LM3886"))
UVP = "0.5*(1+tanh((-v(vee) - 9.25) / 0.1)) * 0.5*(1+tanh((v(vcc) - v(vee) - 12.5) / 0.2))"   # spice/power.py's uvp, on the part's pins
LMS = F.SHEETS["LM3886"]
F.SHEETS.update({
    "OPA2140": (4.5, (15, -15), 1.8e-3, 2.7e-3, None, 1, "TI SBOS498F: 4.5..36 V; IQ 1.8 typ / 2.7 max per channel over temperature"),
    "LM3886_IQMAX": (LMS[0], LMS[1], 85e-3, 85e-3 * 1.0001, "LM3886", 85 / 45, "TI SNAS091C: the 85 mA maximum at +/-28 V (named corner; one scale on Figure 6)"),
    "LM3886P": (LMS[0], LMS[1], 50e-3, 85e-3, "LM3886", 50 / 45, "spice/power.py's LM3886 with its under-voltage input (SNAS091C)"),
})
OURS = {p: ("opamp", f"X1 {{p}} {{n}} {{o}} {{vp}} {{vn}} {c}") for p, c in
        (("OPA2134", "OPA2134"), ("OPA2140", "OPA2140"), ("OPA1655", "OPA1655"), ("LM3886", "LM3886"), ("LM3886_IQMAX", "LM3886_IQMAX"), ("LM3886P", "LM3886PU"))}
if __name__ == "__main__":
    cv = F.curves(os.path.join(HERE, "iq_vs_supply.txt"))
    with tempfile.TemporaryDirectory() as d:
        pu = os.path.join(d, "lm3886pu.lib")
        open(pu, "w").write(f"{lm3886p()}\n.subckt LM3886PU inp inn out vcc vee\nBU u 0 V = {UVP}\nX1 inp inn out vcc vee u LM3886P\n.ends\n")
        b = 0
        for p, (k, inst) in OURS.items():
            libs = [LIB, pu] if p == "LM3886P" else [LIB]
            ref = [REF] if p in ("OPA2134", "OPA1655", "LM3886") else None
            b += F.check_part(libs, p, k, inst, cv, ref=ref)
    print(f"macro_supply (Rickhouse): {b} FAIL"); sys.exit(1 if b else 0)
