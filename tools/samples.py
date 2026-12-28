"""Render the SPICE sample set (SPDX-License-Identifier: AGPL-3.0-or-later): tools/samples.json lists the samples
{"n", "title", "knobs", "di", "start", "dur"}; each is named "NN - Title (G T B Sh C Sag M R) (SOURCE)" and rendered by
tools/render.py (Mic, then Line), at most two ngspice processes at once (two samples in parallel), niced.
    samples.py samples.json OUTDIR VFS SOURCE [--only 01,02]"""
import sys, os, json, subprocess, time
HERE = os.path.dirname(os.path.abspath(__file__))
KEYS = [("gain", "G"), ("treble", "T"), ("bass", "B"), ("shade", "Sh"), ("clip", "C"), ("sag", "Sag"), ("master", "M"), ("reverb", "R")]
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "hardware")); import design as D

def name_of(s, source):
    k = D.knobs(s["knobs"])
    return f"{s['n']:02d} - {s['title']} (" + " ".join(f"{a}{k[n]:g}" for n, a in KEYS) + f") ({s.get('src', source)})"

if __name__ == "__main__":
    spec, outdir, vfs, source = json.load(open(sys.argv[1])), sys.argv[2], float(sys.argv[3]), sys.argv[4]
    only = set(sys.argv[sys.argv.index("--only") + 1].split(",")) if "--only" in sys.argv else None
    maxp = int(os.environ.get("RH_MAXP", "2"))
    os.makedirs(outdir, exist_ok=True); procs = []; jobs = []
    for s in spec:
        if only and f"{s['n']:02d}" not in only: continue
        job = dict(di=s["di"], start=s["start"], dur=s["dur"], vfs=vfs * 10 ** (s.get("gain_db", 0) / 20), knobs=D.knobs(s["knobs"]), name=name_of(s, source),
                   out=outdir, outputs=["mic", "line"], preroll=1.0)
        jp = os.path.join(outdir, f"job_{s['n']:02d}.json"); json.dump(job, open(jp, "w"), indent=1); jobs.append(jp)
    while jobs or procs:
        procs = [p for p in procs if p.poll() is None]
        while jobs and len(procs) < maxp:
            jp = jobs.pop(0); log = open(jp.replace(".json", ".log"), "w")
            procs.append(subprocess.Popen([sys.executable, os.path.join(HERE, "render.py"), jp], stdout=log, stderr=subprocess.STDOUT))
        time.sleep(5)
