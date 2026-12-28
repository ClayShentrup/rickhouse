"""halves12.py CLI_TAPS: every run of six neighboring Clip steps (suite clip_halves), difference R, mean of the four recordings, beside the points of played distortion Clip's stage makes (Clip 0): the 12 settings of clipshare.py on the new Master scale, and clip_wide's (each tone knob at its ends at crunch and lead). STUDY; runs/halves12_p3.json"""
import sys, os, json, subprocess, numpy as np; W = os.path.expanduser("~/rickhouse-eng-work/"); sys.dont_write_bytecode = True; sys.path.insert(0, W + "suite-stepped"); import amp_sanity as A
cli = os.path.abspath(sys.argv[1]); s = json.load(open(W + "engnew/spec_g12.json")); s["stepped_knobs"] = {"clip": 12}; s.setdefault("knob_ranges", {})["clip"] = [0, 11]; amp = A.Amp(s, cli); PM = A._perceptual(); x, cut, nm = A.clip_step_clip(); T = amp.tmp + "/h"; x.astype(np.float32).tofile(T)
def go(kn): r = subprocess.run([cli, T, T + "o", "48000"] + amp.args(kn) + ["tap=cw,po"], check=True, capture_output=True, text=True); return np.fromfile(T + "o", np.float32).astype(float).reshape(-1, 2)
sys.path.insert(0, W + "block/scan"); import quiet; quiet.must(quiet.header(cli), cli)
G = [(8, 5.3), (9, 4.3), (10, 10), (10, 5.3), (9, 5.3), (7, 4.3), (8, 7.4), (8, 9.5), (7, 6.4), (6, 4.3), (6, 6.4), (7, 9.5), (6, 9.5), (5, 6.4)]
S = [(f"{g:g}/{m:g}", dict(gain=g, master=m)) for g, m in G] + [(c[0], c[1]) for c in A.clip_wide_contexts(amp, s["clip_character"])[0]]; H = A.clip_halves(12); out = {}; seen = set()
if "JUDGED" in os.environ: S = S[:5]
for n, kn in S:
    key = json.dumps({**s["base"], **kn}, sort_keys=True)
    if key in seen: continue
    seen.add(key); y0 = go(dict(kn, clip=0)); pt = float(np.mean([A.clip_stage_pct(PM.played_pct(x[c], y0[c, 0]), PM.played_pct(x[c], y0[c, 1])) for c in cut])); Y = [amp.render(x, dict(kn, clip=v)) for v in range(12)]
    R = lambda a, b: float(np.mean([PM.difference_R(Y[a][c], Y[b][c]) for c in cut])); h = [R(a, b) for a, b in H]; w = int(np.argmax(h)); R0 = [R(0, v) for v in range(1, 12)]; out[n] = dict(knobs=kn, points=pt, halves=h, R0=R0)
    print(f"{'over' if max(h) >= .985 else 'ok  '} {'judged' if pt >= 20 else 'not   '} {n}: stage {pt:.1f} points; worst {H[w][0]}-{H[w][1]} {h[w]:.4f}; all {' '.join(f'{v:.4f}' for v in h)}; 0-11 {R0[-1]:.4f}", flush=True); json.dump(out, open(W + "runs/halves12_" + os.environ.get("TAG", "p3") + ".json", "w"))
import shutil; shutil.rmtree(amp.tmp, ignore_errors=True)
J = [v for v in out.values() if v["points"] >= 20]; print(f"halves12: {sum(max(v['halves']) >= .985 for v in J)} of {len(J)} judged settings (20 points or more) at .985 or over; {len(out) - len(J)} not judged")
