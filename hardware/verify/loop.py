"""The power section's loop (SPDX-License-Identifier: AGPL-3.0-or-later): the LM3886 with its voltage + current feedback into
the speaker model and the Zobel. Middlebrook voltage injection at the inverting input (the input is high-impedance, so
T = -V(pn) / V(pnx)); phase margin at the unity crossing, gain margin at -180 degrees."""
import sys, json, re, numpy as np
from spice import run, wr, N
def loop(kn):
    txt = N.build(kn, supply="dc").replace("XPA pinp pn po vps vns LM3886", "XPA pinp pnx po vps vns LM3886\nVINJ pnx pn DC 0 AC 1")
    txt = txt.replace("VEMF emf 0 DC 0 AC 1", "VEMF emf 0 DC 0")
    txt += ".ac dec 100 10 50Meg\n.control\nrun\nlet t = -v(pn)/v(pnx)\nwrdata @D@/l.txt db(t) cph(t)\n.endc\n.end\n"
    d, o = run(txt, "loop")
    f, (db, ph) = wr(d + "/l.txt", 2)
    ph = np.degrees(ph); ph = (ph % 360) - 360   # in (-360, 0]: a dominant-pole loop reads about -90 at mid-band
    k = np.flatnonzero((db[:-1] > 0) & (db[1:] <= 0))[-1]
    fc = f[k]; pm = 180 + ph[k]
    m = np.flatnonzero(np.diff(np.sign(((ph + 180) % 360) - 180)) != 0)
    j = [x for x in np.flatnonzero((ph[:-1] > -180) & (ph[1:] <= -180)) if f[x] > fc]
    gm = -db[j[0]] if j else float("inf")
    return fc, pm, gm, f, db, ph
if __name__ == "__main__":
    for kn in [{}, {"master": 10}, {"sag": 10}]:
        fc, pm, gm, *_ = loop(kn)
        print(f"{json.dumps(kn):20s} crossover {fc/1e3:7.1f} kHz  phase margin {pm:5.1f} deg  gain margin {gm:5.1f} dB")

def loop_p2(kn, p2):
    """the same loop with the LM3886 macro's second pole moved (its value is our assumption: TI publishes no open-loop phase)"""
    import os, tempfile
    from spice import WORK
    lib = open(N.MODELS).read().replace("a0=5.6e5 p2=1.0e6", f"a0=5.6e5 p2={p2:g}")
    path = os.path.join(WORK, f"models_p2_{p2:g}.lib"); open(path, "w").write(lib)
    orig = N.MODELS; N.MODELS = path
    try: return loop(kn)
    finally: N.MODELS = orig
