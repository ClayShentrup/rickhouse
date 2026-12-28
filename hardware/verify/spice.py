"""helpers: run ngspice on a netlist text, read wrdata output (SPDX-License-Identifier: AGPL-3.0-or-later)"""
import os, subprocess, sys, tempfile, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(HERE)), "tools"))
import netlist as N, design as D, ngcheck, ngrun
WORK = os.environ.get("RH_WORK", os.path.join(os.path.dirname(os.path.dirname(HERE)), "work"))
os.makedirs(WORK, exist_ok=True)

def run(text, tag="run", timeout=None, nice=10):
    text = str(text); d = tempfile.mkdtemp(prefix=tag + "_", dir=WORK); cir = os.path.join(d, "x.cir")
    open(cir, "w").write(text.replace("@D@", d)); ngcheck.precheck(text.replace("@D@", d), d)   # (filesource tables past the stop)
    p = ngrun.run(cir, cwd=d, nice=min(nice, 10), timeout=timeout, label=f"{tag} {os.path.basename(d)}")
    # (2026-12-16) the family rule (tools/ngcheck.py): exit 0, no error / abort, every wrdata file at the requested end, not every value
    # zero or constant; one status line per run, and a run that does not count raises
    ngcheck.check(text.replace("@D@", d), p, tag=f"{tag} {os.path.basename(d)}", cwd=d)
    return d, p.stdout + p.stderr

def wr(path, n):
    """wrdata file with n vectors -> x, [y1..yn]"""
    a = np.loadtxt(path); a = np.atleast_2d(a)
    return a[:, 0], [a[:, 2 * k + 1] for k in range(n)]
