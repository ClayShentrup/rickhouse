"""Clip at its hardest against a Silver Jubilee's clipper (SPDX-License-Identifier: AGPL-3.0-or-later), 2026-12-24. The family's reference (jubilee_ref.json, beside the family suite: a
Marshall 2555's front end in ngspice, input jack to the second valve's grid) holds what its diode clipper does to six sines at Gain 0 to 10. Here the same six sines, volts peak at
the jack, go through this amp at Gain 10, and the Clip stage's own output (node cw, like for like: nothing after the clipper on either side) is measured with the reference's metrics.
Judged: at Clip 11, its last position, the perceived distortion (pdl) may exceed the Jubilee's largest over its whole Gain travel by 1.5 dB at most, for every sine and for both LED models of the reference.
Printed beside it: the harshness above 3 kHz, the crest factor and the peak asymmetry.
    jubilee.py [CLIP ...]   (default 0 6 11; 11 is judged)      -> work/jubilee.json"""
import json, os, sys, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE)); sys.path[:0] = [os.path.join(ROOT, "tools"), os.path.dirname(HERE)]
import paths, tran, slot; sys.path.insert(0, paths.suite_dir()); import amp_sanity as AS
SR = 48000; T = 0.8; LIM = 1.5; TONES = [(f, v) for f in (110, 220, 440) for v in (0.05, 0.15)]
REF = json.load(open(os.path.join(paths.suite_dir(), "jubilee_ref.json")))
def render(clip, g):
    n = int(T * SR); t = np.arange(n) / SR; w = np.minimum(1, np.minimum(t / 0.01, (T - t) / 0.01)); x = np.concatenate([np.zeros(int(0.3 * SR))] + [g * v * w * np.sin(2 * np.pi * f * t) for f, v in TONES])
    with slot.spice_slot(2): r = tran.run_segment(x, dict(gain=10, clip=clip), probes=("cw",), supply="dc", source="jack", tag="jub", os_rate=4)
    a = int(0.3 * SR); return [r["cw"][a + k * n + int(0.1 * SR): a + k * n + int(0.7 * SR)] for k in range(len(TONES))], r["_stamp"]
if __name__ == "__main__":
    res = {}; bad = 0
    for c in [int(a) for a in sys.argv[1:]] or [0, 6, 11]:
        y, st = render(c, 1.0); l, _ = render(c, 0.01); print(f"Gain 10, Clip {c}   {st}")
        for (f, v), a, b in zip(TONES, y, l):
            m = AS.jub_metrics(a, b * 100, f, SR) if hasattr(AS, "jub_metrics") else None; assert m, "the suite's reference metrics are not where this check looks"
            over = []
            for led, V in REF["variants"].items():
                rows = V[f"sine{f}_{v:g}"]["rows"]["g"]; k = int(np.argmax([q["pdl"] for q in rows])); q = rows[k]; over.append(m["pdl"] - q["pdl"])
                if led == list(REF["variants"])[0]: top, gk = q, REF["gains"][k]
            ko = c == 11 and max(over) > LIM; bad += ko; res[f"c{c}_{f}_{v:g}"] = dict(m, over=over)
            print(f"  {f} Hz {v:g} V: pdl {m['pdl']:6.2f}, the Jubilee's largest {top['pdl']:6.2f} (Gain {gk}), over it by {max(over):+.2f} dB; above 3 kHz {m['hf']:.1f} / {top['hf']:.1f} dB, crest {m['crest']:.2f} / {top['crest']:.2f}, asymmetry {m['asym_db']:.2f} / {top['asym_db']:.2f} dB{'  FAIL' if ko else ''}", flush=True)
    json.dump(res, open(os.path.join(ROOT, "work", "jubilee.json"), "w"), indent=1); print(f"jubilee: {'FAIL' if bad else 'PASS'}, {bad} of {len(TONES)} sines over the Jubilee's largest by more than {LIM} dB at Clip 11"); sys.exit(1 if bad else 0)
