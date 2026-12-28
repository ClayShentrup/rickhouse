"""endsset.py OUT BASETREE D2 [BETA VP]: BASETREE with every J201 changed to BETA (mA/V^2), VP (the builder's list, stages.py PARTS, which changes all of them together) and J2's trimmer set so that its drain rests at D2 volts. STUDY"""
import sys, os, re, shutil, subprocess, numpy as np; W = os.path.expanduser("~/rickhouse-eng-work/"); d, base, aim = W + sys.argv[1], W + sys.argv[2], float(sys.argv[3])
if os.path.exists(d): shutil.rmtree(d)
os.makedirs(d)
for q in ("source", "tools", "extern"): shutil.copytree(base + "/" + q, d + "/" + q, symlinks=True)
f = d + "/source/dsp/RickhouseValues.h"; s0 = open(f).read()
if len(sys.argv) > 4:
    s0, k = re.subn(r"(struct J201Card \{ static constexpr double beta = )[^,]*, vto = [^,]*,", rf"\g<1>{float(sys.argv[4]) * 1e-3!r}, vto = {float(sys.argv[5])!r},", s0); assert k == 1
np.zeros(48000, np.float32).tofile(d + "/z"); num = lambda n: float(re.search(rf"double {n} = ([^;]*);", s0).group(1)); tot = num("RTQ2A") + num("RTQ2B")
def cc(t, o_): subprocess.run(["nice", "-n", "10", "clang++", "-std=c++20", "-O3" if o_ != "q" else "-O1", "-DNDEBUG", "-ffp-contract=off", *t, "tools/rickhouse_cli.cpp", "-o", o_], cwd=d, check=True)
def rest(V):
    s = s0; A = tot * (V + 15) / 30
    for n, v in (("RTQ2A", A), ("RTQ2B", tot - A)): s, k = re.subn(rf"double {n} = [^;]*;", f"double {n} = {v!r};", s); assert k == 1
    open(f, "w").write(s); cc(["-DRICKHOUSE_TAPS=1"], "q"); subprocess.run([d + "/q", d + "/z", d + "/zo", "48000", "gain=8", "master=5", "tap=d2"], check=True, capture_output=True); return float(np.fromfile(d + "/zo", np.float32)[-4000:].mean())
lo, hi = None, None; v = 30 * num("RTQ2A") / tot - 15; r = rest(v); n = 1; h = {v: r}   # a higher source cuts the current: the drain rises with v
while abs(r - aim) > .01 and n < 16:
    if r < aim: lo = v
    else: hi = v
    if lo is None: v = hi - .3
    elif hi is None: v = lo + .3
    else: v = lo + (hi - lo) * min(.9, max(.1, (aim - h[lo]) / (h[hi] - h[lo])))
    r = rest(v); h[v] = r; n += 1
assert abs(r - aim) <= .01, (v, r); print(f"{sys.argv[1]}: J201 {' '.join(sys.argv[4:]) or 'typical'}, source {v:.4f} V, d2 rests at {r:.3f} V, {n} builds", flush=True); cc([], "rickhouse_cli"); [os.remove(d + "/" + q) for q in ("q", "z", "zo")]
