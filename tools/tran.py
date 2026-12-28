"""ngspice transient of the whole circuit on a DI segment (SPDX-License-Identifier: AGPL-3.0-or-later).
run_segment(emf, knobs) -> dict of node arrays at 48 kHz (the SPICE output is taken at 192 kHz and low-passed / decimated)."""
import json, os, re, sys, time, tempfile, numpy as np
from scipy.signal import resample_poly
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(os.path.dirname(HERE), "hardware")); sys.path.insert(0, HERE)
import netlist as N, design as D, di, ngcheck, ngrun
WORK = os.environ.get("RH_WORK", os.path.join(os.path.dirname(HERE), "work"))

# named solver settings (numerical method only; the run's record names the one used). "robust" (2026-12-17): the set that steps through
# power events, trapezoidal; "gear": Hanwell's whole-amp switch set, the same tolerances on gear 2.
_R = ".options interp reltol=1e-3 abstol=1e-9 vntol=1e-5 chgtol=1e-13 itl4=300 gmin=1e-10 rshunt=1e12 method="
# "block" / "tight": the speaker-switch block's own verifier options; "loose": the house set at reltol 1e-3 (dc_protect.py's fallbacks).
_B = ".options interp reltol=1e-4 abstol=1e-10"
SOLVERS = {"robust": _R + "trap", "gear": _R + "gear maxord=2", "block": _B, "tight": _B + " chgtol=1e-16 trtol=1",
           "loose": ".options interp method=gear maxord=2 reltol=1e-3 abstol=1e-9 vntol=2e-6 itl4=40"}

def read_raw(fn):
    """ngspice's binary raw file, first plot -> (points x variables, names); the first column is the time"""
    b = open(fn, "rb").read(); i = b.index(b"Binary:\n") + 8; h = b[:i].decode("latin1"); n = int(re.search(r"No\. Variables:\s*(\d+)", h).group(1)); m = int(re.search(r"No\. Points:\s*(\d+)", h).group(1))
    return np.frombuffer(b, "<f8", n * m, i).reshape(m, n), [l.split()[1].lower() for l in h.split("Variables:")[-1].strip().splitlines()[:n]]
_AC = {}
def expected(emf, knobs, sr, source):
    """(mask of the 100 ms blocks within 6 dB of the loudest, the least the speaker should give there in V rms): the signal through the netlist's small-signal response, the mixer
    taken as giving 1 V rms at the most and the speaker 5 V, and 0.3 of that"""
    kn = D.knobs(knobs); key = json.dumps([N.src_hash(), kn, source], sort_keys=True); m = sr // 10; n = len(emf) // m; b = np.asarray(emf[:n * m], float).reshape(n, m); r = b.std(1)
    if n == 0 or r.max() < 1e-5: return None, 0.0   # nothing is played
    if key not in _AC:
        os.makedirs(WORK, exist_ok=True); d = tempfile.mkdtemp(prefix="lvl_", dir=WORK);
        open(os.path.join(d, "x.cir"), "w").write(N.build(kn, source=source, supply="dc") + f".ac dec 12 20 20k\n.control\nrun\nwrdata {d}/a.txt vr(mx) vi(mx) vr(po) vi(po) vr(sk) vi(sk)\n.endc\n.end\n")
        ngrun.run("x.cir", cwd=d, nice=10, label="level"); a = np.loadtxt(os.path.join(d, "a.txt")); import shutil; shutil.rmtree(d); q = [a[:, 2 * k + 1] for k in range(6)]; _AC[key] = (a[:, 0], np.hypot(q[0], q[1]), np.hypot(q[2] - q[4], q[3] - q[5]))
    f, h1, h2 = _AC[key]; k = int(np.argmax(r)); X = np.abs(np.fft.rfft((b[k] - b[k].mean()) * np.hanning(m))) / m * 1.633 * 2 ** .5; g = np.fft.rfftfreq(m, 1 / sr); lin = [float(np.sqrt(np.sum((X * np.interp(g, f, h)) ** 2))) for h in (h1, h2)]
    return r > r.max() / 2, 0.3 * min(5.0, lin[1] * min(1.0, 1.0 / max(lin[0], 1e-12)))
def run_segment(emf, knobs, sr=48000, os_rate=4, probes=("po", "sk"), currents=(), supply="xfmr", source="pickup",
                tank=None, tag="seg", nice=10, keep=False, tmax_us=None, build_kw=None, method="gear maxord=2", edit=None, save_extra=(), post="", build=None, solver=None, settle=None, points="grid", level=True):
    # level (2026-12-24, the ruling): a run that plays something has to be heard. The speaker is held against what the setting gives (expected), and the run is refused if it stays under
    # that wherever the signal is loud: an amp that is muted or dead gives figures that look fine. level=False only with the reason beside it.
    # build: a registered deck builder (default netlist.build); edit: a text edit after it, which makes the result a STUDY (ngrun says so)
    # (2026-12-17) save_extra: further vectors to keep in ngspice (not written out); post: control lines run after the analysis
    # (e.g. peaks measured inside ngspice); their printed output is in out["_log"]
    # points: "grid", ngspice's output interpolated to the output grid as it runs (the solver sets' `interp`): sound, levels, times in milliseconds. "solver" (2026-12-24, the ruling of
    # 12-17): every time point ngspice took is kept, `post`'s measures read those, and out["_raw"] holds them; the grid is made from them afterwards. For any peak, break or rating.
    os.makedirs(WORK, exist_ok=True); d = tempfile.mkdtemp(prefix=tag + "_", dir=WORK)
    src = os.path.join(d, "emf.txt"); di.write_source(src, emf, sr)
    tkf = None
    if tank is not None:
        tkf = os.path.join(d, "tank.txt"); di.write_source(tkf, tank, sr)
    txt = (build or N.build)(knobs, source=source, supply=supply, emf_file=src, tank_file=tkf, **(build_kw or {}))
    if edit is not None: txt = edit(txt)   # (a test harness's stimulus edits, e.g. verify/power_cycle.py's mains envelope)
    T = len(emf) / sr; step = 1 / (sr * os_rate); tmax = (tmax_us * 1e-6) if tmax_us else step
    vec = " ".join([f"v({p})" for p in probes] + [f"i({c})" for c in currents])
    txt += (((SOLVERS[solver] if solver else os.environ.get("RH_TRAN_OPTS")) or f".options interp method={method} reltol=5e-4 abstol=1e-9 vntol=2e-6 itl4=40") + "\n"   # (RH_TRAN_OPTS: solver screens only)
            # (2026-12-14) .save only the vectors read back: without it ngspice keeps every node and branch on the output grid in
            # memory (a 3.5 s power-cycle run passed 1 GB in 6 minutes). Output selection only; the solution is unchanged.
            f".save {vec}{(' ' + ' '.join(save_extra)) if save_extra else ''}\n"
            f".tran {step:.17g} {T:.17g} 0 {tmax:.17g}\n.control\nset filetype=binary\nrun\n{post}" + (f"write {d}/out.raw {vec}\nlinearize {vec}\n" if points == "solver" else "") + f"wrdata {d}/out.txt {vec}\n.endc\n.end\n")
    if points == "solver": assert ".options interp " in txt; txt = txt.replace(".options interp ", ".options ")
    open(os.path.join(d, "x.cir"), "w").write(txt)
    ngcheck.precheck(txt, d)   # (2026-12-16) every filesource table past the stop, none timerelative, before ngspice starts
    t0 = time.time()
    # (2026-12-23) the family runner: it stamps the deck (which builder, which tree, any edit), refuses a singular node or a run
    # short of its end, and logs how the operating point was reached
    p = ngrun.run("x.cir", cwd=d, nice=min(nice, 10), check=False, label=f"{tag} {os.path.basename(d)}", settle=settle)
    el = time.time() - t0
    if keep: open(os.path.join(d, "ngspice.log"), "w").write(p.stdout + p.stderr)
    # (2026-12-16) the family rule (tools/ngcheck.py): the run counts only if ngspice exited 0 with no error or abort, out.txt reaches
    # the requested end, and not every value is zero or constant; one status line per run. A stall still raises "stopped early".
    try:
        if not p.ngrun_ok: raise RuntimeError(("ngspice stopped early: " if re.search("too small|end|short|last time", p.ngrun_report) else "ngrun: ") + p.ngrun_report)
        ngcheck.check(txt, p, tag=f"{tag} {os.path.basename(d)}", cwd=d)
        a = np.loadtxt(os.path.join(d, "out.txt"))
        if a.ndim < 2 or a.shape[0] < int(0.99 * len(emf) * os_rate):   # (2026-12-09) a stalled timestep wrote a short file: refuse it
            raise RuntimeError(f"ngspice stopped early ({a.shape[0] if a.ndim == 2 else 1} of {len(emf) * os_rate} rows): "
                               + (p.stdout + p.stderr)[-1500:])
    except Exception:
        if not keep: import shutil; shutil.rmtree(d, ignore_errors=True)
        raise
    names = list(probes) + [f"i:{c}" for c in currents]
    out = {}
    for k, n in enumerate(names):
        y = a[:, 2 * k + 1]
        out[n] = resample_poly(y, 1, os_rate)[: len(emf)]
    if points == "solver":
        a, nm = read_raw(os.path.join(d, "out.raw")); out["_raw"] = {"_t": a[:, 0]} | {n: a[:, 1 + k] for k, n in enumerate(names)}; assert a.shape[1] == len(names) + 1, nm
    if level and "po" in out:
        loud, least = expected(emf, knobs, sr, source); m = sr // 10
        if loud is not None:
            y = out["po"] - out.get("sk", 0); got = float(y[:len(loud) * m].reshape(-1, m).std(1)[loud].max()); out["_level"] = (got, least)
            if got < least: raise RuntimeError(f"STOP, {tag}: the speaker gives {got:.3g} V rms where the signal is loud, at least {least:.3g} V expected at {D.knobs(knobs)}: is the amp muted or dead?")
    out["_secs"] = el; out["_dir"] = d; out["_log"] = p.stdout if post else ""; out["_stamp"] = p.ngrun_stamp; out["_op"] = p.ngrun_op
    if not keep:
        import shutil; shutil.rmtree(d, ignore_errors=True)
    return out
