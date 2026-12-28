"""renumber.py (run in the tree, once, when ladder, tone laws and hold are final): presets, defaults and web player to the new knob scales: Treble's own law, Bass's December 25 law, Master with 511 ohm, Clip's 12 positions. Prints old -> new"""
import re, sys, numpy as np
from scipy.interpolate import PchipInterpolator as P; from scipy.optimize import brentq
k = np.arange(11.); T = P(k, np.array([0, 2.5, 5.6, 11.1, 19.8, 31.5, 45.1, 59.6, 73.8, 87.4, 100]) / 100); B = P(k, np.array([0, 3, 6.4, 10.6, 15.7, 22, 30, 40.5, 54.5, 73.5, 100]) / 100)
oldB = lambda x: .15 * x / 5 if x <= 5 else .15 + .85 * (x - 5) / 5; inv = lambda f, v: 0. if v <= 0 else 10. if v >= 1 else brentq(lambda x: f(x) - v, 0, 10)
M = P([0, 4, 4.25, 5, 5.5, 6, 6.75, 8.25, 10], [0, 4.27, 4.54, 5.34, 5.86, 6.39, 7.17, 8.72, 10]); C = {0: 0, 3: 4, 8: 9}
new = lambda g, t, b, s, c, sag, r, m: (g, round(inv(T, t / 10), 1), round(inv(B, oldB(b)), 1), s, C[int(c)], sag, r, 5.3 if m == 5 else round(float(M(m)), 1))
f = "source/Presets.h"; s = open(f).read(); J = "docs/play/amp.js"; j = open(J).read(); num = lambda v: f"{v:g}"
for m in list(re.finditer(r'\{("[^"]+"),(\s+)([^}]*)\}', s)):
    v = [float(x) for x in m.group(3).split(",")]; n = new(*v); print(m.group(1), v, "->", n); s = s.replace(m.group(0), "{" + (m.group(1) + ",").ljust(24) + ", ".join(num(x) + "" for x in n) + "}")
    a = f"preset('{m.group(1)[1:-1]}', " + ", ".join(num(x) for x in v) + ")"; assert j.count(a) == 1, a; j = j.replace(a, f"preset('{m.group(1)[1:-1]}', " + ", ".join(num(x) for x in n) + ")")
for a, b in (("knob('treble', 6,", "knob('treble', 7,"), ("knob('bass', 4,", "knob('bass', 3.3,"), ("knob('master', 5,", "knob('master', 5.3,"), ("a switch of 11 positions", "a switch of 12 positions"), ("step: 1, fmt: v => String(Math.round(v)) },", "max: 11, step: 1, fmt: v => String(Math.round(v)) },")): assert j.count(a) == 1, a; j = j.replace(a, b)
if "write" in sys.argv: open(f, "w").write(s); open(J, "w").write(j)
