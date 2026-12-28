"""The time picture's mid-note dip (SPDX-License-Identifier: AGPL-3.0-or-later). KEPT CHECK (2026-12-15, the design review's rule for
CJO's G10/M1 shift; moved from the work area 2026-12-16): rerun when anything that shapes drive over a note changes.
The absolute time picture of drive: per pick, the output level at +12 dB minus the level at the natural input, minus 12 (so the
note's own decay cancels), in windows 10-30, 30-60, 100-160 and 380-420 ms after the pick, each against the same difference settled
(0.8-1.2 s). A dip is a window below the settled value; a swell-back is a later window above an earlier one. For: G10/M1 with the block
and with 100 nF / 220 nF (cjo_run.py's screens, the playing set); F's accepted hot corner (block); the final circuit (220 nF, jack
1.82M, 30 Hz stage) at G10/M1 and the hot corner; and the family's 17 reference captures (work/inblock/refs, read only: the suite's
onset stimulus, 12 picks) over each 12 dB span of their sweeps, the comparable drive. Limit: the captures' largest mid-note dip
+ 0.5 dB (1.15 dB).
Reads only (no simulation): the SPICE runs in work/inblock/cjo/<tag>/F55*_L0 / _L12.npz and the captures in work/inblock/refs.
    python hardware/verify/tpic.py                     (prints the table and PASS / FAIL)"""
import os
import sys, numpy as np, soundfile as sf
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE))
SR = 48000; W = ((0.010, 0.030), (0.030, 0.060), (0.100, 0.160), (0.380, 0.420)); ST = (0.8, 1.2)
L = lambda y, i, a, b: 10 * np.log10(np.mean(y[i + int(a * SR):i + int(b * SR)] ** 2) + 1e-30)
def pic(y0, y1, ons, gain=12.0):
    out = []
    for i in ons:
        d = [L(y1, i, a, b) - L(y0, i, a, b) - gain for a, b in W]; s = L(y1, i, *ST) - L(y0, i, *ST) - gain
        out.append(np.array(d) - s)
    return np.array(out)
fmt = lambda r: " ".join(f"{x:+.2f}" for x in r)
D = os.path.join(ROOT, "work", "inblock", "cjo") + os.sep; PK = ("E4 medium", "A2 hard", "D3 hard", "E4 hard", "E5 chord hard")
print("windows 10-30 / 30-60 / 100-160 / 380-420 ms, dB against settled (0.8-1.2 s); level(+12) - level(natural) - 12")
rows = {}
for nm, tag, f in (("G10/M1 block", "blk", "F55g10m1"), ("G10/M1 100 nF", "100n", "F55g10m1"), ("G10/M1 220 nF", "220n", "F55g10m1"),
                   ("hot corner, F accepted (block)", "blk", "F55"), ("hot corner 100 nF", "100n", "F55"),
                   ("G10/M1 final (220 nF, jack 1.82M, 30 Hz stage)", "220nSK", "F55g10m1"), ("hot corner final (220 nF, jack 1.82M, 30 Hz stage)", "220nSK", "F55P")):
    if not all(os.path.exists(f"{D}{tag}/{f}_L{l}.npz") for l in (0, 12)): print(f"== {nm}: not run"); continue
    a, b = np.load(f"{D}{tag}/{f}_L0.npz"), np.load(f"{D}{tag}/{f}_L12.npz")
    p = pic(a["po"] - (a["sk"] if "sk" in a.files else 0), b["po"] - (b["sk"] if "sk" in b.files else 0), a["ons"].astype(int)); rows[nm] = p
    print(f"== {nm}: worst dip {p.min():+.2f} dB")
    for k, r in zip(PK, p): print(f"   {k:14s} {fmt(r)}")
# the family's 17 reference captures (work/inblock/refs: UH-20's 4, Hanwell's 13, rendered by tx.py on stim.wav, aligned as refan.py)
import json
RF = os.path.join(ROOT, "work", "inblock", "refs"); J = json.load(open(f"{RF}/stim.json")); xs, _ = sf.read(f"{RF}/stim.wav"); P0 = J["picks0"]
TAGS = ["full20s", "fresh_crunch", "john", "slo_punch54", "ac30", "astra3", "astra3ts", "astra5", "be100", "be100hg", "jcm800_crunch",
        "jcm800_ten", "jtm45", "plexi", "recto", "superbass_jump", "superbass_trouble"]
ref, refnm = [], []
for tag in TAGS:
    Y = {g: sf.read(f"{RF}/rl_{tag}_g{g:+d}.wav", always_2d=True)[0].mean(axis=1) for g in (-12, -9, -6, -3, 0, 3, 6, 9, 12)}
    seg = xs[P0:P0 + SR]; c = np.correlate(Y[0][P0:P0 + SR + 2000], seg[: SR // 2], "valid"); lag = int(np.argmax(np.abs(c)))
    ons = [P0 + i + lag for i in J["ons"]]
    for g0 in (-12, -9, -6, -3, 0):   # every 12 dB span, as the ladder's limits
        p = pic(Y[g0], Y[g0 + 12], ons); ref.append(p); refnm.append(f"{tag} {g0:+d}")
    print(f"== ref {tag:17s} per window min over picks and spans: " + "  ".join(f"{np.concatenate(ref[-5:])[:, j].min():+.2f}" for j in range(4)))
R = np.concatenate(ref)
print(f"== the references' envelope over all captures, spans and picks, per window: " + "  ".join(f"{R[:, j].min():+.2f} .. {R[:, j].max():+.2f}" for j in range(4)))
for nm, p in rows.items():
    out = [(k, j) for k in range(len(p)) for j in range(4) if not (R[:, j].min() - 1e-9 <= p[k, j] <= R[:, j].max() + 1e-9)]
    print(f"   {nm:32s} " + ("inside the references in every window" if not out else "outside at " + ", ".join(f"{PK[k]} {['10-30', '30-60', '100-160', '380-420'][j]} ({p[k, j]:+.2f})" for k, j in out)))
# the shape: the largest swell-back (a window's rise over the lowest earlier window, after the picture has fallen) per pick
def sb(r): return max([r[j] - r[:j].min() for j in range(1, len(r)) if r[:j].min() < r[0] + 1e-12 or True] + [0.0])
def sbk(r): return max([r[j] - min(r[:j]) for j in range(1, len(r))] + [0.0])
print("swell-back (largest rise of a window over an earlier lower one), worst pick:")
for nm, p in rows.items(): print(f"   {nm:32s} {max(sbk(r) for r in p):.2f} dB  (per pick " + " ".join(f"{sbk(r):.2f}" for r in p) + ")")
SB = [sbk(r) for r in R]  # (over all captures and spans)
print(f"   references: largest {max(SB):.2f} dB; picks with any swell-back over 0.1 dB: {sum(s > 0.1 for s in SB)} of {len(SB)}; "
      f"its 90th percentile {np.percentile(SB, 90):.2f} dB")
# a dip that swells back, strictly: a later window below the first (10-30 ms) one, then a rise after it (the depth below the first window)
def mid(r): return max([min(r[0] - r[j], r[k] - r[j]) for j in range(1, 3) for k in range(j + 1, 4)] + [0.0])
print("mid-note dip (a window below the 10-30 ms one that later swells back; depth = the smaller of the fall and the rise):")
for nm, p in rows.items(): print(f"   {nm:32s} {max(mid(r) for r in p):.2f} dB  (per pick " + " ".join(f"{mid(r):.2f}" for r in p) + ")")
MD = [mid(r) for r in R]
print(f"   references: largest {max(MD):.2f} dB; over 0.1 dB in {sum(s > 0.1 for s in MD)} of {len(MD)} picks; per capture and span: "
      + ", ".join(f"{t} {max(MD[k * 60:(k + 1) * 60]):.2f}" for k, t in enumerate(TAGS)))
LIM = max(MD) + 0.5   # the ladder's margin rule for a dB quantity: the captures' largest plus 0.5 dB (as the span-loss limit)
print(f"   limit (the captures' largest + 0.5 dB, the ladder's margin rule): {LIM:.2f} dB -> " + "; ".join(f"{nm} {'PASS' if max(mid(r) for r in p) <= LIM else 'FAIL'}" for nm, p in rows.items()))
