"""oneset.py OUT BASETREE POSITION BETA VP: BASETREE with one J201 position (Q1, Q2, Q3 = Clip's pair, Q4 = the last pair, Q5 = Shade's) on its own card, all others typical; then endsset.py puts J2's drain back to 11.3 V. A pair's halves are matched parts and change together. STUDY"""
import sys, os, re, shutil, subprocess; W = os.path.expanduser("~/rickhouse-eng-work/"); o, base, q, b, v = sys.argv[1:6]; T = W + "ends/_" + os.path.basename(o); q = int(q[1])
if os.path.exists(T): shutil.rmtree(T)
os.makedirs(T); [shutil.copytree(W + base + "/" + d, T + "/" + d, symlinks=True) for d in ("source", "tools", "extern")]
def edit(f, subs):
    p = T + "/source/dsp/" + f; s = open(p).read()
    for a, c, n in subs: assert s.count(a) == n, (f, a, s.count(a)); s = s.replace(a, c)
    open(p, "w").write(s)
edit("CircuitKit.h", [("inline const J201Curves kJ201;\n", f"inline const J201Curves kJ201;\nstruct CardV : values::J201Card {{ static constexpr double beta = {float(b) * 1e-3!r}, vto = {float(v)!r}; }};   // STUDY\ninline const rootstock::dsp::FastParkerSkellern<CardV> kCardV; inline int gQ = {int(q == 5)}; struct Use {{ int o; explicit Use(int k) : o(gQ) {{ gQ = k; }} ~Use() {{ gQ = o; }} }};\n", 1),
    ("const auto e = kJ201.ch.eval(vgs, vgs - vgd); return", "if (gQ) { const auto e = kCardV.eval(vgs, vgs - vgd); return {e.id, e.gm + e.gds, -e.gds}; } const auto e = kJ201.ch.eval(vgs, vgs - vgd); return", 1)])
p = T + "/source/dsp/Rickhouse.h"; s = open(p).read()
for k in (1, 2, 3, 4): n = s.count(f"jq{k}.solve("); assert n >= 1, k; s = s.replace(f"jq{k}.solve(", f"(kit::Use({int(q == k)}), jq{k}).solve(")
open(p, "w").write(s); subprocess.run([sys.executable, W + "endsset.py", o, "ends/_" + os.path.basename(o), "11.3"], check=True); shutil.rmtree(T)
