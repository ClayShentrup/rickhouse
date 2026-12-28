"""Re-make a rendered sample's Mic file from its saved Line render (no SPICE): Mic = cab.mic(Line), -18 LUFS, -1.5 dBFS limiter,
float WAV -> Opus. (SPDX-License-Identifier: AGPL-3.0-or-later)     remic.py JOB.json"""
import sys, os, json, numpy as np
import cab, render
job = json.load(open(sys.argv[1])); tag = job["name"].split(" ")[0]
line = np.load(os.path.join(job["out"], tag + "_line_raw.npy")).astype(float)
L, pk = render.finish(cab.mic(line), os.path.join(job["out"], job["name"] + ".wav"), os.path.join(job["out"], job["name"] + ".opus"))
print(json.dumps(dict(name=job["name"], lufs=round(L, 2), peak_dbfs=round(pk, 2))))
