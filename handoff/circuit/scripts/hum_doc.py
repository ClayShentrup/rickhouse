"""DESIGN's hum section on be8306d's figures, the +-15 V ripple with it: hum_doc.py TREE HUM_LINES.txt"""
import re, sys
D = sys.argv[1] + "/hardware/DESIGN.md"; s = open(D).read(); T = open(sys.argv[2]).read(); blocks = T.split("over the threshold, dB | counts")[1:]
R = [{int(m[1]): [x.strip() for x in m[0].split("|")] for m in re.finditer(r"^\s*(\d+) \|.*$", b, re.M)} for b in blocks]; assert len(R) == 5 and all(len(r) == 17 for r in R)
def sub(a, b):
    global s; assert s.count(a) == 1, (s.count(a), a[:70]); s = s.replace(a, b)
sub("## Hum at the speaker (2026-12-25)", "## Hum at the speaker (2026-12-27)")
sub("tree 4bca0df; Clip 0, Sag 3, Reverb 0, the tone knobs at the defaults)", "commit be8306d; Clip 0, Sag 3, Reverb 0, the tone knobs at the defaults)")
sub("None of the 34 does, nor any of the 51 at three quieter settings (below the table); the nearest to being heard, 120 Hz at Gain 10 / Master 10, is 30 dB under the threshold.",
    "None of the 34 does, nor any of the 51 at three quieter settings (below the table); the nearest to being heard, 120 Hz at Gain 10 / Master 10, is 32 dB under the threshold. These tables leave the +15 and -15 V rails without ripple; with it, see below the second one.")
sub("Gain 8 / Master 5: hum, dBV", "Gain 8 / Master 5.3: hum, dBV")
a = s.index("| 60 | 38.9 | -116.0"); b = s.index("\n\n", a); s = s[:a] + "\n".join(f"| {h} | {R[0][h][4]} | {R[0][h][1]} | {R[0][h][2]} | {R[0][h][5]} | {R[1][h][1]} | {R[1][h][2]} | {R[1][h][5]} |" for h in (60, 120, 180, 240, 300, 420, 600, 1020)) + s[b:]
sub("(tree 006b5f9, Sag 0)", "(Sag 0)")
a = s.index("| Gain 0 / Master 0 | -116.1"); b = s.index("\n\n", a)
s = s[:a] + "\n".join(f"| {n} | " + " | ".join(f"{r[60][i]} / {r[120][i]}" for i in (1, 2, 5)) + " |" for n, r in zip(("Gain 0 / Master 0", "Gain 0 / Master 10", "Gain 3 / Master 2"), R[2:])) + """

**The ripple of the +15 and -15 V rails** comes on top. Q2's stiff bias lets about twice as much of the -15 V rail through as before. With the amp idling the reservoirs carry 19.6 and 19.1 mV rms at 120 Hz. The regulators take off 57 dB (LM317) and 60 dB (LM337) by their sheets'
typical figures at 10 V out without a capacitor at ADJ, 3.5 dB less at 15 V out. Added in the worst phase, 120 Hz at Gain 10 / Master 10 goes from -100.6 to -83.9 dBV: 16 dB under the threshold, 22 dB under the hiss. No line counts at any of the five settings,
nor with 10 dB less rejection, where that line is 7 dB under the threshold and 13 dB under the hiss. This part is by calculation from the netlist's transfer; `supply_hum.py` doesn't do it yet.""" + s[b:]
sub("is -54.1 dBV (-56.3 dBV(A)) at the defaults and -25.6 dBV (-27.7 dBV(A)) at Gain 10 / Master 10.", "is -54.0 dBV (-56.2 dBV(A)) at the defaults and -28.4 dBV (-30.4 dBV(A)) at Gain 10 / Master 10.")
open(D, "w").write(s); print("HUM TEXT WRITTEN")
