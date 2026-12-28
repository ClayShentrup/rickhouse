"""The two J201 pairs with halves that do not match (SPDX-License-Identifier: AGPL-3.0-or-later), 2026-12-23: every ordered pair of the accept window's
corners, and the hotter half 20 K warmer (Vp more negative by 2.2 mV/K, beta down 0.5 %/K). For each: the speaker's DC from the whole amp's operating point,
the driven half's share of the tail, and the pair's own static curve: small-signal gain, and the second and third harmonic with 0.1 V peak on its gate.
Judged: the speaker's DC may not move with ANY pairing (1 mV): the circuit holds it, not selection. Selection sets how alike the halves sound: the parts
list asks for halves within RULE (Vp, beta) of each other, and at every corner of the window such a pair must keep 0.5 dB of gain, H2 under -35 dB at
0.1 V and at least a third of the tail in each half. Pairings outside the rule are listed, not judged (a half can be off there)."""
import os, sys, itertools, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [HERE]
import stages as ST
from spice import run, wr, N, D
C = {p: ST.PARTS[p] for p in ST.PARTS if not p.startswith("bin")}
RULE = (0.040, 0.10)   # how far two halves of a pair may truly differ: Vp (V), beta
READ = (0.030, 0.06)   # what the guide asks of the readings, so that their own error fits inside RULE: j201_bag.py
def warm(q): return dict(beta=q["beta"] * 0.9, vp=q["vp"] - 0.044)
def deck(pair, a, b): return N.build({}, source="jack", supply="dc", jfets={f"Q{pair}A": a, f"Q{pair}B": b})
def op(pair, a, b):
    return ST.values(run(deck(pair, a, b) + f".control\nop\nprint v(po) v(sk) v(d{pair}a) v(d{pair}b) v(s{pair})\n.endc\n.end\n", "pairs")[1])
def curve(pair, a, b):
    t = deck(pair, a, b); import re
    keep = [l for l in t.splitlines() if re.match(rf"(X?JQ{pair}[AB]|RS{pair}[AB]|RT{pair}|RD{pair}[AB]|VJ|VN15|\.include)", l, re.I)]; card = "\n".join(re.findall(rf"^\.model J201Q{pair}[AB] NJF\(.*\n(?:\+.*\n)*", t, re.M) + re.findall(rf"^\.subckt J201MX_Q{pair}[AB] .*?^\.ends \S+$", t, re.M | re.S))
    ga = {3: "gja", 4: "g4a"}[pair]; out = {3: "d3a", 4: "d4b"}[pair]; gb = "" if pair == 3 else "VGB g4b 0 0\n"
    try: d, o = run("* one pair\n" + "\n".join(keep) + "\n" + card + f"\nVIN {ga} 0 0\n{gb}.dc VIN -0.1 0.1 0.001\n.control\nrun\nwrdata @D@/p.txt v({out})\n.endc\n.end\n", "pairs"); x, (y,) = wr(d + "/p.txt", 1)
    except RuntimeError as e:
        if "every value in p.txt is constant" not in str(e): raise
        return 1e-6, 0.0, 0.0            # the driven half is off over the whole sweep
    th = 2 * np.pi * np.arange(256) / 256; Y = np.abs(np.fft.rfft(np.interp(0.1 * np.sin(th), x, y))); return np.gradient(y, x)[len(x) // 2], 20 * np.log10(Y[2] / Y[1]), 20 * np.log10(Y[3] / Y[1])
if __name__ == "__main__":
    bad = 0; out = {}
    for pair, Rd in ((3, D.CLIPJ["Rd"]), (4, D.DRV["Rd"])):
        R = {}
        for (na, a), (nb, b) in itertools.product(C.items(), C.items()):
            for w in ("", " A+20K", " B+20K"):
                if w and na != nb: continue
                qa, qb = dict(beta=a[0], vp=a[1]), dict(beta=b[0], vp=b[1]); qa = warm(qa) if "A" in w else qa; qb = warm(qb) if "B" in w else qb
                v = op(pair, qa, qb); ia, ib = [(D.VJ - v[f"v(d{pair}{h})"]) / Rd for h in "ab"]; R[na, nb + w] = (1e3 * (v["v(po)"] - v["v(sk)"]), ia / (ia + ib), v[f"v(d{pair}a)"], v[f"v(d{pair}b)"]) + curve(pair, qa, qb)
        r0 = R["card", "card"]; dc = [r[0] - r0[0] for r in R.values()]; sh = {k: min(r[1], 1 - r[1]) for k, r in R.items()}
        print(f"pair Q{pair}: speaker DC {r0[0]:+.3f} mV with the card, moves {min(dc):+.4f} .. {max(dc):+.4f} mV over {len(R)} pairs; smaller half's share of the tail {min(sh.values()):.2f} at {min(sh, key=sh.get)}")
        bad += max(map(abs, dc)) > 1; print(f"   outside the rule: {sum(s < 0.1 for s in sh.values())} of {len(R)} pairings leave a half with under a tenth of the tail")
        for nm, sel in (("same part both halves", [r for k, r in R.items() if k[0] == k[1]]), ("one half 20 K warmer", [r for k, r in R.items() if "K" in k[1]]), ("any two parts", list(R.values()))):
            g = 20 * np.log10(np.abs([r[4] / r0[4] for r in sel])); print(f"   {nm:22s} gain {g.min():+.2f} .. {g.max():+.2f} dB   H2 {min(r[5] for r in sel):.1f} .. {max(r[5] for r in sel):.1f} dB   H3 {min(r[6] for r in sel):.1f} .. {max(r[6] for r in sel):.1f} dB   (card {r0[5]:.1f}, {r0[6]:.1f})")
        print("   ten most lopsided: " + "; ".join(f"{a} / {b}: share {R[a, b][1]:.2f}, H2 {R[a, b][5]:.0f}" for a, b in sorted(sh, key=sh.get)[:10]))
    print("how close two halves must be: the card with the grounded half's Vp moved, then its beta")
    for pair in (3, 4):
        r0 = curve(pair, dict(beta=1.304, vp=-.5961), dict(beta=1.304, vp=-.5961))
        for nm, L in (("Vp mV", [(x, dict(beta=1.304, vp=-.5961 + x / 1e3)) for x in (-200, -100, -50, -25, 25, 50, 100, 200)]), ("beta %", [(x, dict(beta=1.304 * (1 + x / 100), vp=-.5961)) for x in (-25, -10, 10, 25)])):
            print(f"   Q{pair} {nm}: " + "  ".join(f"{x:+d}: {20 * np.log10(abs(c[0] / r0[0])):+.1f} dB, H2 {c[1]:.0f}" for x, q in L for c in [curve(pair, dict(beta=1.304, vp=-.5961), q)]) + f"   (matched: H2 {r0[1]:.0f})")
    for pair, Rd in ((3, D.CLIPJ["Rd"]), (4, D.DRV["Rd"])):
        w = []
        for n, (b, v) in C.items():
            m = dict(beta=b, vp=v); r0 = curve(pair, m, m)
            for sv, sb in itertools.product((-1, 1), (-1, 1)):
                q = dict(beta=b * (1 + sb * RULE[1]), vp=v + sv * RULE[0]); c = curve(pair, m, q); o = op(pair, m, q); ia, ib = [(D.VJ - o[f"v(d{pair}{h})"]) / Rd for h in "ab"]
                w.append((abs(20 * np.log10(abs(c[0] / r0[0]))), c[1], min(ia, ib) / (ia + ib), n))
        f = sum(g > 0.5 or h > -35 or sh < 1 / 3 for g, h, sh, _ in w); bad += f
        print(f"within the rule, Q{pair}: gain moves {max(x[0] for x in w):.2f} dB at most, H2 {max(x[1] for x in w):.1f} dB at most ({max(w, key=lambda x: x[1])[3]}), smaller half {min(x[2] for x in w):.2f} of the tail; {f} of {len(w)} fail")
    print(f"pairs: {'PASS' if not bad else 'FAIL'}, {bad} faults (speaker DC over 1 mV with any pairing; a pair inside the rule over 0.5 dB, H2 over -35 dB or under a third of the tail)")
    sys.exit(1 if bad else 0)
