"""A simulation counts only if it really ran (SPDX-License-Identifier: AGPL-3.0-or-later). (2026-12-16, the family rule after a UH-20
tool read dead ngspice runs as measurements: a deck that died on a duplicate element name returned every node at zero.)

check(deck, proc, tag) -> one status line, printed per run; raises RuntimeError if the run does not count:
  - ngspice must exit 0 and print no error, abort or timestep failure;
  - every wrdata file in the deck must exist and reach the requested end: the last time point at the .tran stop, the last .ac /
    .noise frequency at the sweep's stop, the last .dc point at the first sweep's stop;
  - a run whose every measured value is exactly zero or constant is a failure, never a result (wrdata columns, and the 'name = value'
    lines that print / meas write);
  - every XSPICE filesource table reaches the .tran stop and none uses timerelative=true (sources(); precheck() runs it before
    ngspice starts);
  - a truncated run's message contains "stopped early", so the harnesses that retry a stall on other solver options still do.
Used by tools/tran.py (run_segment) and hardware/verify/spice.py (run), so every tool on either inherits it; harnesses that call
ngspice themselves call check() directly."""
import os, re, numpy as np

_SUF = {"f": 1e-15, "p": 1e-12, "n": 1e-9, "u": 1e-6, "m": 1e-3, "k": 1e3, "meg": 1e6, "g": 1e9, "t": 1e12, "mil": 25.4e-6}
def num(s):
    """a SPICE number with its scale suffix ('2.2u', '10Meg', '1e-3')"""
    m = re.match(r"^([-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?)(meg|mil|[fpnumkgt])?", s.strip().lower())
    if not m: raise ValueError(s)
    return float(m.group(1)) * _SUF.get(m.group(2) or "", 1.0)

# (fatal output: ngspice's error and abort lines. 'Warning' lines and notes are not failures.)
FATAL = re.compile(r"(?im)^.*(\berror\b|timestep too small|simulation\(s\) aborted|doanalyses:|\bfatal\b|unknown subckt|"
                   r"could not find|no such vector|unknown device|unable to find definition|singular matrix|gmin stepping failed|"
                   r"source stepping failed|iteration limit reached|duplicate).*$")
BENIGN = re.compile(r"(?i)(^\s*warning|reltol|abstol|vntol|chgtol|trtol|^\s*note:)")

def _analyses(deck):
    """(kind, end, first sweep step or None) for each analysis card or control command in the deck"""
    out = []
    for ln in deck.splitlines():
        w = ln.strip().split()
        if not w: continue
        k = w[0].lower().lstrip(".")
        try:
            if k == "tran" and len(w) >= 3: out.append(("tran", num(w[2]), None))
            elif k == "ac" and len(w) >= 5: out.append(("ac", num(w[4]), None))
            elif k == "dc" and len(w) >= 5: out.append(("dc", num(w[3]), num(w[4])))
            elif k == "noise" and len(w) >= 7: out.append(("noise", num(w[-1]), None))
            elif k == "op" and len(w) == 1: out.append(("op", None, None))
        except ValueError:
            pass
    return out

def _wrfiles(deck):
    return [ln.split()[1] for ln in deck.splitlines() if ln.strip().lower().startswith("wrdata ") and len(ln.split()) > 1]

def _last_row(p):
    """the last non-empty line of a table file, read from its end"""
    with open(p, "rb") as fh:
        fh.seek(0, 2); n = fh.tell(); k = min(n, 4096)
        while True:
            fh.seek(n - k); ls = [l for l in fh.read(k).splitlines() if l.strip()]
            if len(ls) > 1 or k == n: return ls[-1].decode().split()
            k = min(n, 2 * k)

def sources(deck, cwd=None):
    """(2026-12-16, the family rule from UH-20) XSPICE's filesource restarts its table from the first row once time passes the last
    row: a table that ends before the transient's stop steps the source back to its t = 0 value (a silent step that an end-time check
    passes). Every filesource table must reach the .tran stop (the writers hold the last value 3 samples past it), and none may use
    timerelative=true. Returns one note per table; raises RuntimeError on a table that breaks the rule."""
    stops = [e for k, e, _ in _analyses(deck) if k == "tran"]
    notes = []
    for m in re.finditer(r"(?is)\.model\s+(\S+)\s+filesource\s*\((.*?)\)", deck):
        nm, body = m.group(1), m.group(2)
        fm = re.search(r'file\s*=\s*"([^"]+)"', body)
        if re.search(r"(?i)timerelative\s*=\s*true", body):
            raise RuntimeError(f"filesource {nm}: timerelative=true (the family rule: absolute table times only)")
        if not fm or not stops: continue
        p = fm.group(1) if os.path.isabs(fm.group(1)) else os.path.join(cwd or ".", fm.group(1))
        if not os.path.exists(p): raise RuntimeError(f"filesource {nm}: no table {p}")
        g = lambda k, d: float(re.search(rf"(?i){k}\s*=\s*\[?\s*([-+.\deE]+)", body).group(1)) if re.search(rf"(?i){k}\s*=", body) else d
        last = float(_last_row(p)[0]) * g("timescale", 1.0) + g("timeoffset", 0.0)
        if last < max(stops) * (1 + 1e-12):
            raise RuntimeError(f"filesource {nm}: its table ends at {last:.9g} s, before the .tran stop {max(stops):.9g} s "
                               "(the source would restart from its first row)")
        notes.append(f"{nm} table to {last:.6g} s")
    return notes

def precheck(deck, cwd=None):
    """before ngspice starts: the filesource tables (sources()); raises on a table that breaks the rule"""
    return sources(deck, cwd)

def _reached(kind, end, step, x):
    if len(x) < 2: return False
    xl = float(x[-1])
    if kind == "tran": return xl >= end * (1 - 1e-9) - 1.01 * abs(x[-1] - x[-2])
    if kind in ("ac", "noise"):
        r = abs(x[-1] / x[-2]) if x[-2] else 1.0
        return xl >= end / max(r, 1.0) * (1 - 1e-6)
    if kind == "dc": return abs(xl - end) <= 0.51 * abs(step or 0) + 1e-9 * max(1.0, abs(end))
    return True

def check(deck, proc, tag="run", cwd=None, quiet=False):
    """deck: the netlist text as run (wrdata paths absolute, or relative to cwd); proc: the CompletedProcess"""
    txt = (proc.stdout or "") + (proc.stderr or "")
    tail = txt[-1500:]
    def fail(why, early=False):
        raise RuntimeError(f"ngspice {'stopped early' if early else 'run does not count'} ({tag}): {why}\n{tail}")
    try: srcs = sources(deck, cwd)
    except RuntimeError as e: fail(str(e))
    bad = [m.group(0).strip() for m in FATAL.finditer(txt) if not BENIGN.search(m.group(0))]
    early = any(re.search(r"(?i)timestep too small|aborted|doanalyses", b) for b in bad)
    if proc.returncode != 0: fail(f"exit {proc.returncode}" + (f"; {bad[0][:200]}" if bad else ""), early)
    if bad: fail(bad[0][:200], early)
    an = _analyses(deck); ends = [a for a in an if a[0] != "op"]
    files = _wrfiles(deck); live = 0; reach = []
    for f in files:
        p = f if os.path.isabs(f) else os.path.join(cwd or ".", f)
        if not os.path.exists(p): fail(f"no output file {os.path.basename(p)}", True)
        try: a = np.atleast_2d(np.loadtxt(p))
        except Exception as e: fail(f"unreadable output {os.path.basename(p)}: {e}", True)
        if a.size == 0: fail(f"empty output {os.path.basename(p)}", True)
        if a.shape[0] == 1: a = a.reshape(1, -1)
        x = a[:, 0]
        if ends:
            ok = [e for e in ends if _reached(e[0], e[1], e[2], x)]
            if not ok: fail(f"{os.path.basename(p)} ends at {x[-1]:.6g} ({a.shape[0]} points), short of the requested "
                            + " / ".join(f"{k} {e:.6g}" for k, e, _ in ends), True)
            reach.append(f"{ok[0][0]} to {x[-1]:.6g} of {ok[0][1]:.6g}")
        ys = a[:, 1::2] if a.shape[1] % 2 == 0 else a[:, 1:]
        if a.shape[0] > 1: n_live = int(np.sum(np.ptp(ys, axis=0) > 0))
        else: n_live = int(np.sum(ys != 0))
        if n_live == 0: fail(f"every value in {os.path.basename(p)} is " + ("zero" if not np.any(ys) else "constant"))
        live += n_live
    vals = [float(v) for v in re.findall(r"(?im)^\s*[\w@\[\]().:#,-]+\s+=\s+([-+]?(?:\d+\.?\d*|\.\d+)(?:e[-+]?\d+)?)(?=\s|$)", proc.stdout or "")]
    if not files and vals:
        if len(vals) == 1 and vals[0] == 0: fail("the only measured value is zero")
        if len(vals) > 1 and len(set(vals)) == 1: fail(f"every measured value is {vals[0]:g}")
        live = len(set(vals))
    if not files and not vals and an and all(a[0] == "op" for a in an): fail("no values printed")
    line = (f"  [ngspice {tag}: exit 0, " + (", ".join(reach) if reach else ("op" if not ends else ", ".join(f"{k} to {e:.6g} requested (no output file: no abort printed)" for k, e, _ in ends)))
            + f", {live} live value{'s' if live != 1 else ''}" + (f", {len(srcs)} filesource table{'s' if len(srcs) != 1 else ''} past the stop" if srcs else "") + "]")
    if not quiet: print(line, flush=True)
    return line
