"""Every op-amp stage's own loop (SPDX-License-Identifier: AGPL-3.0-or-later), 2026-12-25; DESIGN.md, "The op-amps' loops". The built netlist with the strays a board has: at every - input the part's own input capacitance
(differential and common-mode, its data sheet) and 5 pF of copper, more where Clip's switch is wired to it (clip_wiring.py: the wires' lengths and pF per cm, and the ladders resistor by resistor with the wires at every joint), 300 pF on the lead from the pair's follower to the Clip switch, the common-mode capacitance and 5 pF at every + input too, and 100 pF at every output; four ways, the lowest counts (least). The loop is broken at the - input of one op-amp at a time and read between its two inputs, so that what comes
back to the + input counts too (T = -(V+ - V-) as the circuit returns it over (V+ - V-) as the op-amp gets it; the inputs take no current); the phase margin at every unity crossing, the least counts. 45 degrees at least.
The open-loop curves are the cards' (typical gain-bandwidth, one second pole, the output's resistance), not the makers' measured phase.
  stageloop.py [--wires 1.5] [--clip 0,1,...] [--only S1A,S1S] [--add "C1 a b 10p; ..."] [--set '{"gain":10}']
  stageloop.py --value "CS1P=64.6p;RS1P=990" ...   the same with parts at the ends of their tolerance
  stageloop.py --gbw 1.3 ...   the bandwidth of every OPA2134 that many times its typical 8 MHz (its sheet gives no ends)
  stageloop.py --strings   Clip's four op-amps with the drive stage's input held at 0.06 to 9 V, both ways, so that the LED strings and the ceilings conduct
  stageloop.py --rectifier Shade's two rectifier op-amps with 1, 3 and 12.5 uA pushed into the side chain, both ways, so that a diode conducts"""
import argparse, json, re, sys
import numpy as np
from spice import run, wr, N, D
import clip_wiring as W
CIN = dict(OPA2134=(8.0, 6.0), OPA1642=(8.0, 6.0), OPA1655=(9.1, 1.9), OPA4140=(10.0, 7.0), OPA2140=(10.0, 7.0))   # pF, differential, common-mode: SBOS058C 8 + 6, SBOS484D 8 + 6, SBOS901C 9.1 + 1.9, SBOS498 10 + 7
WIRED = dict(S1an=1e12 * W.hang("C"), S1n=1e12 * W.hang("B"))   # pF, the - inputs the switch's wires reach: Clip's decks C and B
def laid(t, pos):
    """the deck with Clip's ladders resistor by resistor, a joint's copper and wires on each"""
    k = [l for l in t.splitlines() if l.split()[:1] and l.split()[0] in W.TAIL]; assert len(k) == 4, k
    for l in k: t = t.replace(l + "\n", "\n".join(W.chain(l.split(), pos)) + "\n", 1)
    s = re.search(r"(?m)^\.nodeset (.*)$", t); v = dict(re.findall(r"v\((\S+?)\)=(\S+)", s[1])) if s else {}; v = {} if any(x.lower().startswith("ja") for x in v) else v; j = []   # held off center: the joints need a start too, those on the tap at its voltage, the others by their share of the ladder
    for l in k if v else []:
        q = [c.split() for c in W.chain(l.split(), pos) if c[0] == "R"]; d, i = W.TAIL[l.split()[0]]; x, y = (float(v.get(l.split()[n], 0)) for n in (3 - i, i)); R = sum(float(c[3]) for c in q); a = 0
        hit = False
        for c in q:
            a += float(c[3]); hit = hit or c[2] == l.split()[i]
            if c[2].startswith("j"): j.append(f"v({c[2]})={y if hit else x + (y - x) * a / R:.4g}")
    return t.replace(s[0], s[0] + " " + " ".join(j)) if j else t
GBW = float(sys.argv[sys.argv.index("--gbw") + 1]) if "--gbw" in sys.argv else 1.0   # the gain-bandwidth of every OPA2134, times typical
CARD = re.compile(r"(?m)^X(\S+) (\S+) (\S+) (\S+) (\S+) (\S+) (OPA\d+)$")
HELD = tuple(float(x) for x in sys.argv[sys.argv.index("--held") + 1].split(",")) if "--held" in sys.argv else (0.06, 0.12, 0.18, 0.25, 0.35, 0.5, 0.75, 1, 1.25, 1.5, 1.75, 2, 2.5, 3, 3.75, 4.5, 6, 9)   # V at the drive stage's input
VALUE = dict(x.split("=") for x in sys.argv[sys.argv.index("--value") + 1].split(";")) if "--value" in sys.argv else {}   # parts at another value, for the ends of a tolerance
LEAD = dict(gao=300.0)   # pF, the wires from the pair's follower to deck A, behind its 100 ohm
def bench(c, v):
    """Clip's lines alone (clip_turn.py's), the drive stage's input held at v volts and the share stage's foot grounded, not on its capacitor: the strings and the ceilings conduct from about 2 to 4 V"""
    b = N.build(dict(gain=10, clip=c, sag=0), supply="dc").splitlines(); i, j = ([k for k, l in enumerate(b) if l.startswith(x)] for x in ("RPDX ", "RBP1 ")); assert len(i) == len(j) == 1; r = D.clip_decks()[c]
    o = v * (1 + r["B"] / D.CLIPS["R0s"]); o = max(min(o, v + 1.8), v - 1.8); m = max(min(o, 4.2), -4.2); w = m * (1 + D.CLIPS["Rmf"] / D.CLIPS["Rg"]); u = max(min(w, 4.9), -4.9)   # deck D's bottom stands on a capacitor: at rest it divides nothing
    near = dict(S1ai=v, S1ax=v, S1an=v, S1agc=v, S1n=v, S1o=o, S1c=m, S1dv=m, S1dbc=m, S1mn=m, S1mo=w, S1c2=u, cw=u)   # where the solver starts
    return f"* Clip held off center\n.include {N.MODELS}\nVEMF emf 0 DC 0 AC 1\nREMF emf 0 1k\nVP15 vp15 0 {D.VOP}\nVN15 vn15 0 {-D.VOP}\nVJF vj 0 {D.VJ}\nVGAO gao 0 0\nVHOLD jo2 0 {v:g}\nRLDT cw 0 10k\n" + "\n".join(l for l in b[i[0]:j[0]] if l.strip()) + "\nVZGC S1gc 0 0\n.nodeset " + " ".join(f"v({k})={x:.4g}" for k, x in near.items()) + "\n"
def seeded(t, pos):
    """bench()'s text with a start from which the solver finds the operating point by itself"""
    for _ in range(6):
        try: run(laid(t, pos) + "\n.control\nop\nprint all\n.endc\n.end\n", "sloopop"); return t
        except Exception as e:
            if "fallback" not in str(e): raise
            v = dict(re.findall(r"(?m)^(\w+) = (-?[\d.]+e[+-]\d+)", open(re.search(r"\(log (\S+)\)", str(e))[1]).read())); assert len(v) > 20; t = re.sub(r"(?m)^\.nodeset .*$", ".nodeset " + " ".join(f"v({k})={x}" for k, x in v.items() if k != "time"), t)
    return t
def least(*a, **k):
    """each stage's lowest margin of four readings: the differential capacitance between the inputs, or all of it from the - input to ground; the + input without wires, or with 20 pF of them"""
    r = [loops(*a, **k, across=x, pwire=w) for x in (True, False) for w in (0.0, 20.0)]; return [min(z, key=lambda q: q[4]) for z in zip(*r)]
def loops(kn, only=None, add="", board=5.0, load=100.0, text=None, across=True, pwire=0.0):
    t = laid(text or N.build(kn, supply="dc"), int(kn.get("clip", 0))); assert t.count("VEMF emf 0 DC 0 AC 1") == 1
    for k, x in VALUE.items(): t, m = re.subn(rf"(?m)^({k} \S+ \S+) \S+$", rf"\1 {x}", t); assert m == 1, (k, m)
    if GBW != 1: t, m = re.subn(rf'(?m)^\.include "?{re.escape(N.MODELS)}"?$', f'.include {W.lib(8e6 * GBW)}', t); assert m == 1, m
    t = t.replace("VEMF emf 0 DC 0 AC 1", "VEMF emf 0 DC 0"); st = CARD.findall(t); assert len(st) == len(re.findall(r"(?m)^X\S+ .*OPA\d", t)), "an op-amp the pattern misses"
    for nm, p, n, o, vc, ve, part in st:
        t = t.replace(f"X{nm} {p} {n} {o} {vc} {ve} {part}\n", f"X{nm} {p} zz{nm} {o} {vc} {ve} {part}\nVZ{nm} zz{nm} {n} DC 0 AC 0\nCZN{nm} {n} 0 {CIN[part][1] + (0 if across else CIN[part][0]) + board + WIRED.get(n, 0):g}p\n" + (f"CZD{nm} {p} {n} {CIN[part][0]:g}p\n" if across else "") + (f"CZP{nm} {p} 0 {CIN[part][1] + board + pwire:g}p\n" if p != "0" else "") + f"CZO{nm} {o} 0 {load:g}p\n", 1)
    t += "".join(f"CZL{o} {o} 0 {c:g}p\n" for o, c in LEAD.items() if re.search(rf"(?m)^R\S+ \S+ {o} ", t)); todo = [s for s in st if not only or s[0] in only]; assert todo
    c = "\n".join(f"alter @vz{s[0].lower()}[acmag] = 1\nac dec 50 1k 300meg\nwrdata @D@/{s[0]}.txt vr({'zz0' if s[1] == '0' else s[1]}) vi({'zz0' if s[1] == '0' else s[1]}) vr({s[2]}) vi({s[2]}) vr(zz{s[0]}) vi(zz{s[0]})\nalter @vz{s[0].lower()}[acmag] = 0" for s in todo)
    d, out = run(t + "VZZ0 zz0 0 0\nRZZ0 zz0 0 1k\n" + add.replace(";", "\n") + f"\n.control\n{c}\n.endc\n.end\n", "sloop"); r = []
    for nm, p, n, o, _, _, part in todo:
        f, y = wr(f"{d}/{nm}.txt", 6); p_, n_, z_ = (y[k] + 1j * y[k + 1] for k in (0, 2, 4)); T = -(p_ - n_) / (p_ - z_); m = 20 * np.log10(abs(T)); ph = np.degrees(np.unwrap(np.angle(T)))
        k = np.flatnonzero((m[:-1] > 0) & (m[1:] <= 0)); assert len(k), (nm, "no crossing"); x = [((360 + ph[i] + (ph[i + 1] - ph[i]) * m[i] / (m[i] - m[i + 1])) % 360 - 180, f[i]) for i in k]; pm, fc = min(x); r.append((nm, part, n, o, pm, fc, float(np.interp(1e4, f, m))))
    return r
if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--wires", type=float, default=1.0); ap.add_argument("--lead", type=float); ap.add_argument("--gbw", type=float); ap.add_argument("--held"); ap.add_argument("--value"); ap.add_argument("--rectifier", action="store_true"); ap.add_argument("--clip", default=",".join(map(str, range(N.D.CLIP_TOP + 1)))); ap.add_argument("--only"); ap.add_argument("--add", default=""); ap.add_argument("--set", default="{}"); ap.add_argument("--strings", action="store_true"); a = ap.parse_args(); worst = {}
    if a.rectifier: a.clip = "5"
    for c in [int(x) for x in a.clip.split(",")]:
        for v in ([s * x for x in HELD for s in (1, -1)] if a.strings else [s * x for x in (1, 3, 12.5) for s in (1, -1)] if a.rectifier else [None]):
            for near in (1, 1.04, 0.96, 1.08, 0.92, 1.02, 0.98, 1.06, 0.94, 0.9, 0.88):   # a held voltage at which the solver finds no operating point of its own (ngrun refuses it): one close by
                try: r = least(dict(shade=10), ("FW1", "FW2"), f"IHPX 0 hpx DC {v * near:g}u") if a.rectifier else least(dict(json.loads(a.set), clip=c), a.only and a.only.split(","), a.add, text=None if v is None else seeded(bench(c, v * near), c)); break
                except Exception as e:
                    if v is None or "fallback" not in str(e) or near == 0.88: raise
            for nm, part, n, o, pm, fc, lg in r:
                if nm not in worst or pm < worst[nm][0]: worst[nm] = (pm, fc, lg, f"{c}" if v is None else f"{c}, {v:+g} uA" if a.rectifier else f"{c}, held at {v:+g} V", part, n, o)
    for nm, (pm, fc, lg, c, part, n, o) in sorted(worst.items(), key=lambda z: z[1][0]): print(f"{'FAIL' if pm < 45 else 'ok  '} {nm:5s} {part} ({n} -> {o}): {pm:5.1f} degrees at {fc / 1e6:5.2f} MHz (Clip {c}); {lg:.0f} dB of loop at 10 kHz")
    bad = sum(w[0] < 45 for w in worst.values()); print(f"stageloop: {'FAIL' if bad else 'PASS'}, {bad} of {len(worst)} stages under 45 degrees; Clip {a.clip}; Clip's wires {W.WIRE['deck'] * W.WIRE['times']:g} and {W.WIRE['lead'] * W.WIRE['times']:g} cm, {W.WIRE['pf']:g} pF per cm   netlist {N.src_hash()}"); sys.exit(int(bad > 0))
