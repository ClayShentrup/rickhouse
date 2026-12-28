"""Q2's bias (SPDX-License-Identifier: AGPL-3.0-or-later), 2026-12-23: the ruling's conditions on the diode in its bias and its trimmer. What the drain does after the setting is q2rest.py's.
  q2bias.py set              the trimmer for each part of stages.PARTS (25 C, the design's drain voltage), its range, the wiper open -> work/q2bias_set.json
  q2bias.py tone PART TEMP   196 Hz, 0.16 V peak at the jack = 0 dB, stepped 0 / +6 / +12 dB, Gain 10, Sag 0, Shade 0, stiff supply; Q2 takes the part
                             and it and its bias diode ALONE are at TEMP, the rest of the amp at 25 C (the whole amp's drift: drift.py)
  q2bias.py burst            a soft tone (-12 dB), 500 ms at +12 dB, the soft tone again (the card, 25 C)
  q2bias.py all | report     every run not yet kept | the table: H2 within 3 dB and level within 0.5 dB of the card at 25 C, at 0 and +6 dB
  q2bias.py control          the same limits on a bias without the diode (RH_Q2TRIM=nodiode) or one before (off, plain), its card part against itself at 25 C: this must FAIL, or the check proves nothing
  q2bias.py recover OLD      after the burst, the amp's memory of it: per 20.4 ms frame, how far the note still is from its OWN settled one (harmonics 1 to 20 as complex
                             amplitudes, all together, dB under the note), for this bias, OLD's (a variant's file) beside it. Limit 30 dB for the
                             first two frames (to 41 ms), 40 to 102 ms, 50 after: whether a player could hear it (DESIGN.md "What a loud note leaves behind", with
                             the two earlier limits). Known to fail it: CS2B 47 uF (RH_Q2TRIM=6040,47e-6). RH_TAIL=t47 passes
  q2bias.py rails            what the +-15 V and +22 V rails' ripple and noise put on the speaker, through every path (.ac), beside RH_Q2TRIM=off
  Q2_VAR=NAME names a variant's files (RH_TAIL=off, say)"""
import json, os, sys, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE)); sys.path[:0] = [os.path.join(ROOT, "tools"), HERE]
import tran, slot, stages as ST
from spice import run, wr, N, D
SR = 48000; F = 196.0; V0 = 0.16; W = os.path.join(ROOT, "work"); OUT = os.path.join(W, "q2bias"); VAR = os.environ.get("Q2_VAR") or os.environ.get("RH_Q2TRIM") or "design"; KN = dict(gain=10.0, sag=0.0, shade=0.0, reverb=0.0)
REAL = [p for p in ST.PARTS if not p.startswith(("bin", "Linear"))]; SETF = os.path.join(W, f"q2bias_set_{VAR}.json"); T1, STP = 0.15, 0.4; NFR = 12
def jf(p):
    if p == "card": return None
    b, v = ST.PARTS[p]; d = dict(beta=b, vp=v)
    if D.Q2_TRIM: d["trim"] = json.load(open(SETF))[p]
    return {"Q2": d}
def hk(y):
    y = y - y.mean(); Y = np.abs(np.fft.rfft(y * np.blackman(len(y)))) ** 2; fr = np.fft.rfftfreq(len(y), 1 / SR); H = [Y[np.abs(fr - k * F) < 8].sum() for k in (1, 2, 3)]
    return 10 * np.log10(np.mean(y ** 2)), 10 * np.log10(H[1] / H[0]), 10 * np.log10(H[2] / H[0])
def go(nm, env, p, temp):
    os.makedirs(OUT, exist_ok=True); fn = f"{OUT}/{VAR}_{nm}.npz"; src = N.src_hash()
    if os.path.exists(fn) and str(np.load(fn)["src"]) == src: return
    t = np.arange(len(env)) / SR; x = V0 * np.convolve(env, np.ones(240) / 240, "same") * np.sin(2 * np.pi * F * t)
    with slot.spice_slot(int(os.environ.get("SLOTS", 2))): r = tran.run_segment(x, KN, probes=("po", "sk", "d2", "s2b"), supply="dc", source="jack", tag="q2b", os_rate=2, build_kw=dict(jfets=jf(p), temp=25, heat={"Q2": temp} if temp != 25 else None))
    np.savez(fn, src=src, y=r["po"] - r["sk"], d2=r["d2"], s2b=r["s2b"], stamp=r["_stamp"]); print("kept", fn, f"{r['_secs']:.0f} s", flush=True)
def tone(p, temp): go(f"tone_{p.replace(' ', '_')}_{temp:g}", np.r_[np.zeros(int(T1 * SR)), np.repeat([1, 2, 4.0], int(STP * SR))], p, temp)
def burst(): go("burst", np.r_[np.full(int(0.4 * SR), 0.25), np.full(int(0.5 * SR), 4.0), np.full(int(0.6 * SR), 0.25)], "card", 25)
def rows(p, temp):
    z = np.load(f"{OUT}/{VAR}_tone_{p.replace(' ', '_')}_{temp:g}.npz"); n = int(0.2 * SR)
    return [hk(z["y"][int((T1 + (k + 1) * STP) * SR) - n - 240:][:n]) for k in range(3)], z["d2"][int(0.05 * SR):int(0.14 * SR)].mean()
def report():
    ref, _ = rows("card", 25); bad = 0; print("Q2's part; Q2 and its bias diode alone at the temperature, the rest at 25 C: rest drain, then level / H2 / H3 against the card at 25 C at 0, +6, +12 dB (the last not judged)")
    print("   the card at 25 C: " + "  ".join(f"H2 {r[1]:.1f} H3 {r[2]:.1f}" for r in ref))
    for tc in (0, 25, 50):
        for p in REAL:
            r, d = rows(p, tc); e = [[a - b for a, b in zip(x, y)] for x, y in zip(r, ref)]; f = any(abs(q[0]) > 0.5 or abs(q[1]) > 3 for q in e[:2]); bad += f
            print(f"   {tc:3g}C {p:17s} {d:6.2f} V  " + "  ".join(f"{q[0]:+.2f} / {q[1]:+5.1f} / {q[2]:+.1f}" for q in e) + ("  FAIL" if f else ""))
    print(f"q2bias tone: {'PASS' if not bad else 'FAIL'}, {bad} of {3 * len(REAL)} rows over 0.5 dB or 3 dB of H2   {np.load(f'{OUT}/{VAR}_tone_card_25.npz')['stamp']}")
def control():
    assert VAR != "design"; ref, _ = rows("card", 25); bad = 0
    for tc in (0, 25, 50):
        r, d = rows("card", tc); e = [[a - b for a, b in zip(x, y)] for x, y in zip(r, ref)]; f = any(abs(q[0]) > 0.5 or abs(q[1]) > 3 for q in e[:2]); bad += f
        print(f"   {VAR} {tc:3g}C card {d:6.2f} V  " + "  ".join(f"{q[0]:+.2f} / {q[1]:+5.1f} / {q[2]:+.1f}" for q in e) + ("  FAIL" if f else ""))
    print(f"q2bias control, the bias before ({VAR}): {'FAIL as it must' if bad else 'PASSES: the check proves nothing'}, {bad} of 2 heated rows over the limits   {np.load(f'{OUT}/{VAR}_tone_card_50.npz')['stamp']}")
def recover(old):
    n4 = 4 / F * SR; m = int(round(n4)); K = range(1, 21)
    def amps(v):
        y = np.load(f"{OUT}/{v}_burst.npz")["y"]; o = []
        for i in range(26):
            a = int(0.9 * SR) + 240 + int(round(i * n4)); t = np.arange(a, a + m) / SR; u = t - t.mean()
            c = np.linalg.lstsq(np.column_stack([np.cos(2 * np.pi * F * k * t) for k in K] + [np.sin(2 * np.pi * F * k * t) for k in K] + [np.ones(m), u, u * u]), y[a:a + m], rcond=None)[0]; o.append(c[:20] - 1j * c[20:40])
        return np.array(o)
    a, b = amps(old), amps(VAR); own = lambda x: 20 * np.log10(np.sqrt((np.abs(x - x[-6:].mean(0)) ** 2).sum(1)) / np.abs(x[:, 0]))[:NFR]
    A, B = own(a), own(b); L = -np.r_[30, 30, 40, 40, 40, np.full(NFR - 5, 50.0)]; e = B - L; i = int(e.argmax()); ok = e[i] <= 0
    for nm, v in (("limit", L), (VAR, B), (old, A)): print(f"   {nm:10s} " + " ".join(f"{q:+6.1f}" for q in v))
    print(f"q2bias memory, {VAR}: {'PASS' if ok else 'FAIL'}, least room {-e[i]:.1f} dB, in frame {i} ({B[i]:.1f} dB under the note, limit {L[i]:.0f}); {old} beside it   {np.load(f'{OUT}/{VAR}_burst.npz')['stamp']}")
def burstrep():
    n = int(round(4 / F * SR)); fr = {}
    for v in sorted(f[:-10] for f in os.listdir(OUT) if f.endswith("_burst.npz")):
        z = np.load(f"{OUT}/{v}_burst.npz"); a = int(0.9 * SR); m = lambda q, i: q[i:i + n].mean(); st = [m(z["s2b"], a - n * 3), m(z["d2"], a - n * 3)]; r0 = [m(z["s2b"], int(0.38 * SR) - n), m(z["d2"], int(0.38 * SR) - n)]
        ys = [hk(z["y"][a + 240 + k * n:][:n]) for k in range(26)]; e = ys[-1]; print(f"{v:10s} during the burst: s2b {st[0] - r0[0]:+.3f} V, drain mean {st[1] - r0[1]:+.2f} V. After it, per {1e3 * n / SR:.0f} ms, against the settled soft note:")
        print("     level " + " ".join(f"{y[0] - e[0]:+.2f}" for y in ys[:14])); print("     H2    " + " ".join(f"{y[1] - e[1]:+.1f}" for y in ys[:14])); print("     drain " + " ".join(f"{m(z['d2'], a + 240 + k * n) - m(z['d2'], a + 240 + 25 * n):+.2f}" for k in range(14)))
def setp():
    r = {p: ST.trim(p, KN) for p in ST.PARTS}; json.dump(r, open(SETF, "w")); print("trimmer:", {p: round(v, 3) for p, v in r.items()})
    print("the wiper open, drain (V):", {p: round(ST.values(run(ST.net(p, r[p], 25, KN).replace("RTQ2W wtr wtm", "RTQ2W wtr open0").replace("RTQ2A ", "ROPN open0 0 1e9\nRTQ2A ") + ".control\nop\nprint v(d2)\n.endc\n.end\n", "opn")[1])["v(d2)"], 2) for p in ST.PARTS})
def rails():
    for src in ("VP15 vp15", "VN15 vn15", "VJ vj"):
        t = N.build(dict(KN, master=10.0, gain=float(os.environ.get("Q2_G", 10))), supply="dc").replace("VEMF emf 0 DC 0 AC 1", "VEMF emf 0 DC 0"); l = next(x for x in t.splitlines() if x.startswith(src)); t = t.replace(l, l.replace(" 0 ", " 0 DC ") + " AC 1")
        d, o = run(t + ".ac dec 20 20 20k\n.control\nrun\nwrdata @D@/h.txt vdb(po,sk)\n.endc\n.end\n", "q2rail"); f, (h,) = wr(d + "/h.txt", 1)
        print(f"{VAR:7s} {src[:4]} to the speaker, dB at 60 / 120 / 240 / 1k / 5k / 10k:", " ".join(f"{np.interp(x, f, h):+.1f}" for x in (60, 120, 240, 1000, 5000, 10000)))
if __name__ == "__main__":
    c = sys.argv[1]
    if c == "tone": tone(sys.argv[2], float(sys.argv[3]))
    elif c == "recover": recover(sys.argv[2])
    elif c == "all":
        burst()
        for tc in (25, 0, 50):
            for p in REAL: tone(p, tc)
    else: {"set": setp, "burst": burst, "report": report, "burstrep": burstrep, "rails": rails, "control": control}[c]()
