"""SPICE samples (SPDX-License-Identifier: AGPL-3.0-or-later): a DI excerpt through the whole netlist in ngspice, then the
output switch's positions (Line = the speaker terminals; Mic = Line through the provisional cab curve), level-matched to
-18 LUFS with a lookahead peak limiter at -1.5 dBFS (nothing else), float WAV, then Opus 128k VBR from the WAV (opusenc).

    render.py JOB.json            JOB: {"di": path, "start": s, "dur": s, "vfs": volts at 1.0 full scale, "knobs": {...},
                                         "name": "03 - Edge of breakup (...)", "out": dir, "outputs": ["mic", "line"],
                                         "preroll": 1.0, "reverb_pass": false}
With reverb up, two passes: the first records the input coil's current (the send is ahead of the return, so it does not depend
on it), tools/spring.py turns it into the tank's output EMF, and the second pass runs with that EMF at the recovery stage."""
import os, sys, json, subprocess, numpy as np, soundfile as sf
from scipy.ndimage import minimum_filter1d
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import tran, di, spring, cab
D = tran.D
SR = 48000

def limit(y, ceil_db=-1.5, look=0.003, rel=0.05):
    """lookahead peak limiter: gain = min over the window of ceiling/|x|, released with 50 ms"""
    ceil = 10 ** (ceil_db / 20); a = np.abs(y)
    need = np.minimum(1, ceil / np.maximum(a, 1e-12)); g = minimum_filter1d(need, size=2 * int(look * SR) + 1)
    k = np.exp(-1 / (rel * SR)); s = 1.0; out = np.empty_like(g)
    for i in range(len(g)):
        s = g[i] if g[i] < s else k * s + (1 - k) * g[i]; out[i] = s
    return y * out

def finish(y, path_wav, path_opus, target=-18.0):
    import pyloudnorm as pl
    m = pl.Meter(SR); g = target - m.integrated_loudness(y)
    for _ in range(3):   # the limiter takes a little loudness: re-aim
        z = limit(y * 10 ** (g / 20)); L = m.integrated_loudness(z); g += target - L
        if abs(target - L) < 0.05: break
    sf.write(path_wav, z.astype(np.float32), SR, subtype="FLOAT")
    subprocess.run(["opusenc", "--quiet", "--bitrate", "128", "--vbr", path_wav, path_opus], check=True)
    return L, 20 * np.log10(np.abs(z).max())

def render(job):
    pre = job.get("preroll", 1.0); st = max(job["start"] - pre, 0.0); pre = job["start"] - st
    x = di.load_di(job["di"], st, job["dur"] + pre) * job["vfs"]
    x[: int(0.2 * SR)] *= np.linspace(0, 1, int(0.2 * SR))
    pad = np.zeros(int(0.4 * SR)); x = np.concatenate([pad, x])        # 0.4 s of silence: the supply settles from its .op
    emf = di.emf_from_jack(x); n0 = len(pad) + int(pre * SR)
    kn = job["knobs"]; tag = job["name"].split(" ")[0]
    probes = ("po", "sk")
    if kn.get("reverb", 0) > 0:
        r1 = tran.run_segment(emf, kn, probes=probes, currents=("VISND",), tag=tag + "a")
        tk = spring.tank(r1["i:VISND"], SR, D.TANK["i_rated"], D.TANK["v_rated"])
        r = tran.run_segment(emf, kn, probes=probes, tank=tk, tag=tag + "b")
        secs = r1["_secs"] + r["_secs"]
    else:
        r = tran.run_segment(emf, kn, probes=probes, tag=tag); secs = r["_secs"]
    line = (r["po"] - r["sk"])[n0:]
    os.makedirs(job["out"], exist_ok=True)
    np.save(os.path.join(job["out"], tag + "_line_raw.npy"), line.astype(np.float32))
    res = {"secs": secs, "speaker_peak_v": float(np.abs(line).max())}
    for o in job.get("outputs", ["mic", "line"]):
        y = cab.mic(line) if o == "mic" else line
        nm = job["name"] + ("" if o == "mic" else " - Line")
        L, pk = finish(y, os.path.join(job["out"], nm + ".wav"), os.path.join(job["out"], nm + ".opus"))
        res[o] = dict(lufs=round(L, 2), peak_dbfs=round(pk, 2))
    return res

if __name__ == "__main__":
    print(json.dumps(render(json.load(open(sys.argv[1]))), indent=1))
