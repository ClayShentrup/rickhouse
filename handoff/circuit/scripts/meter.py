import os, sys, re; T = os.path.expanduser(sys.argv[1]); sys.path[:0] = [T + "/hardware/verify", T + "/tools"]
from spice import run, N, D
for tc in (25, 40):
    for nm, e in (("no meter", ""), ("10M", "RMET d2 0 10e6\n"), ("1M", "RMET d2 0 1e6\n")):
        for x in (0, .01, .02, .03):
            try:
                o = run(N.build(dict(gain=8 - x), source="jack", supply="dc", temp=tc) + e + ".control\nop\nprint v(d2) v(s2b)\n.endc\n.end\n", "mt")[1]; print("METER", tc, nm, re.findall(r"v\((\w+)\) = (\S+)", o), flush=True); break
            except Exception as ex: pass
        else: print("METER", tc, nm, "refused")
