"""One lost contact on Clip's switch (SPDX-License-Identifier: AGPL-3.0-or-later), 2026-12-27; DESIGN.md, "A lost contact on Clip". Every deck's common goes to its ladder's far end, where the leads to the main board leave, so an open contact leaves the whole ladder in circuit;
B and C run on two decks each, with their own wires, so one open contact or wire there changes nothing.
The rule: with any one contact open the amp is within 0.8 dB of what it was, or quieter, at every position, quiet and loud; opened while a chord rings, nothing is left standing at Clip's output:
  - it ends within 2 mV of the mean the same state has with the contact open from the start, read after three time constants of the slowest capacitor an opened contact touches (slow(): the pad's 50 uF behind deck A's whole ladder), at least 1 s. Until 12-27 it was read after one second,
    a guess from before that capacitor stood there, and Clip 0 with deck A open missed it by 0.08 mV. The later time lets that row through, and that is known: "no DC" is meant to catch charge that stays, and this is a tail that ends. So the time is the same for every row, one second is still printed,
    and what such a tail can still do is read: the contact closes again. At every position, both ways, what Clip's charges add to the jump (added()) stays under clip_turn.py's 0.95 of a plain 3 dB step. A jump as such isn't judged there: an ideal switch, too, clicks when a contact brings 8 dB back, and quieter is allowed
  - the state's own mean is no larger than the largest any normal position has under the same chord. Where it is, the opening is read as clip_turn.py reads a turn's contact, at the speaker, and has to stay under the same 0.95. The coupling capacitors behind Clip take the mean away, but not the bump while it arrives
  clip_lost.py [POS ...] [--both]     (--both: also both contacts of B, and of C, and an open ladder, for the build notes; no verdict)
  clip_lost.py wires     no solver: the wiring as a network, every contact and every wire opened alone at every position, what is left between the leads; two older ways to wire it that have to fail; and the builder's table of ohms, with what it can tell apart
At the speaker, through the filters behind Clip (clip_turn.tail), the hard chord also through the driver's limit and the power amplifier's 26 V."""
import sys, os
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import clip_turn as C, clip_wiring as W
from spice import N, D
FULL = {d: max(C.R[d]) for d in "ABCD"}; AMPS = (0.1, 1.0, 3.0, 10.0); LIMIT = 0.8; STEP = 0.95; DC = 2e-3; BACK = (0.02, 0.1, 0.3, 1.0); OPEN = 1e9   # V left standing at Clip's output
assert all(abs(FULL[d] - sum(r for r, _ in D.CLIPS[d])) < 1e-6 for d in "ABCD"), "the wire goes to the ladder's far end"
def lost(p, both=False):
    """[(name, state)] at position p: what each lost contact leaves"""
    a = C.Pair.at(p); put = lambda **k: tuple(k.get(d, v) for d, v in zip("ABCDE", a)); o = [("A", put(A=FULL["A"])), ("D", put(D=FULL["D"]))]
    return a, o + ([("both of B", put(B=FULL["B"])), ("both of C", put(C=FULL["C"])), ("both leads of B", put(B=OPEN)), ("both leads of C", put(C=OPEN))] if both else [])
TOP = D.CLIP_TOP
def net(k, pos, way="built"):
    """[(name, node, node, ohm)] of one ladder with its decks and leads. way: "built"; "one lead": single leads to the main board; "jumpers": deck to deck, lug to lug and common to common, single leads, as it stood on 12-27"""
    o = []; at = [0]; J = way == "jumpers"
    for r, p in D.CLIPS[k]: o.append(("", f"p{at[-1]}", f"p{p}", r)); at.append(p)
    far = f"p{at[-1]}"
    for j in range(W.DECKS[k]):
        first = J and j; lug = lambda p: f"l0_{p}" if first else f"p{p}"
        o += [(f"deck {j + 1}'s wire to a lug", lug(p), f"l{j}_{p}", 1e-3) for p in range(TOP + 1)] + [(f"deck {j + 1}'s contact", f"l{j}_{pos}", f"c{j}", 0.05), (f"deck {j + 1}'s common wire", f"c{j}", "c0" if first else far, 1e-3)]
    for n in range(W.LEADS[k] if way == "built" else 1): o += [(f"a lead at the near end", "p0", "X", 1e-3), (f"a lead at the far end", "c0" if J else far, "Y", 1e-3)]
    return o
def ohm(el):
    """between the main board's two pads, X and Y"""
    seen = {"X"}; more = True
    while more: n = {z for _, x, y, _ in el if (x in seen) != (y in seen) for z in (x, y)} - seen; seen |= n; more = bool(n)
    if "Y" not in seen: return np.inf
    i = {x: m for m, x in enumerate(sorted(seen - {"Y"}))}; G = np.zeros((len(i),) * 2)
    for _, x, y, r in el:
        for a, b in ((x, y), (y, x)):
            if a in i: G[i[a], i[a]] += 1 / r
            if a in i and b in i: G[i[a], i[b]] -= 1 / r
    v = np.zeros(len(i)); v[i["X"]] = 1; return float(np.linalg.solve(G, v)[i["X"]])
def opened(way):
    """(how many were opened, [(deck, what, ohm left against ohm, position)] of those that aren't allowed): B and C may not change; A and D may go to the whole ladder, which is quieter"""
    n = 0; o = []; T = D.clip_decks()
    for k in "ABCD":
        for pos in range(TOP + 1):
            el = net(k, pos, way); r0 = ohm(el); assert abs(r0 - T[pos][k]) < 0.1, (k, pos, r0, T[pos][k])
            for i, e in enumerate(el):
                if not e[0]: continue
                r = ohm(el[:i] + el[i + 1:]); n += 1
                if abs(r - r0) > 0.1 and not (k in "AD" and abs(r - FULL[k]) < 0.1): o.append((k, e[0], r, r0, pos))
    return n, o
def wires():
    """the wiring's own check"""
    bad = 0
    for way in ("built", "one lead", "jumpers"):
        n, o = opened(way); ko = bool(o) == (way == "built"); bad += ko; g = {}
        for k, what, r, r0, pos in o: g.setdefault((k, what, "nothing in circuit" if np.isinf(r) else "the whole ladder" if abs(r - FULL[k]) < 0.1 else "another value"), []).append(pos)
        print(f"{'FAIL' if ko else 'ok  '} {way}: {n} contacts and wires opened, {len(o)} not allowed" + ("" if way == "built" else " (has to have some)") + "".join(f"; {k}, {what}: {left} at {len(set(p))} positions" for (k, what, left), p in g.items()))
    T = D.clip_decks(); print("| Clip | " + " | ".join(f"deck {k}" for k in "ABCD") + " |\n|---|---|---|---|---|")
    for pos in range(TOP + 1): print(f"| {pos} | " + " | ".join("0" if T[pos][k] == 0 else f"{T[pos][k]:.1f}" if T[pos][k] < 1000 else f"{T[pos][k]:,.0f}" for k in "ABCD") + " |")
    near = min((abs(T[a][k] - T[b][k]) / max(T[a][k], T[b][k]), k, a, b) for k in "ABCD" for a in range(TOP + 1) for b in range(a)); ko = near[0] < 0.01; bad += ko
    print(f"{'FAIL' if ko else 'ok  '} two lugs swapped show: the closest two values of one deck are {100 * near[0]:.1f} % apart (deck {near[1]}, {near[3]} and {near[2]})"); print(f"clip_lost wires: {'FAIL' if bad else 'PASS'}, no single open contact or wire of {opened('built')[0]} makes the amp louder" if not bad else f"clip_lost wires: FAIL, {bad} rows"); return bad
def level(q, s):
    """dB, rms over a period at the speaker (hard: behind the limits)"""
    y = (q.S2 if q.amp >= 10 else q.S)[s]; return C.db(np.std(y))
def slow():
    """s after which a leftover is judged"""
    L = {l.split()[0]: l.split() for l in C.stage()}; c = lambda n: C.farads(L[n][3]); r = lambda n: float(L[n][3]); assert L["CPD0"][1] == L["RPD0"][2] and L["CS1DBC"][1] == L["RS1DB"][2]
    return max(1.0, float(np.ceil(3 * max(c("CPD0") * (r("RPD0") + FULL["A"]), c("CS1DBC") * (r("RS1DB") + FULL["D"])))))
def click(q, t, y, a, b, x, T):
    """what the speaker has beyond a clean switch from a to b at x: the larger of clip_turn's reading of a turn's contact (5 ms, against the plain 3 dB step in the same stretch) and the worst 1 ms in all of T s against that step's worst 1 ms (a bump of the mean takes longer than 5 ms)"""
    ph = int(round(x / C.DT)); w = np.arange(2, int(T / C.DT)); h = (w + ph) % C.NP; d = C.beyond(np.interp((ph + w) * C.DT, t, y), q.S[a][h], q.S[b][h], w * C.DT); z = q.level(a, b); n = int(C.WIN / C.DT)
    return max(float(C.rms1(d[:n]) / C.rms1(z[h[:n]])), float(C.rms1(d) / C.rms1(np.tile(z, 2))))
def added(q, t, y, a, b, x, T):
    """what Clip's own charges add to a jump from a to b at x: the speaker less what an ideal switch gives, from the settled sound of the one circuit straight to that of the other at Clip's output, no charge left anywhere, through the same filters behind it; its worst 1 ms in T s against that of a plain 3 dB step.
    click() can't judge a contact that takes or brings 8 dB at once: the ideal switch itself reads up to 1.52 there (Clip 0's deck A, 2026-12-27)"""
    sr = C.UP * C.OS * C.SR; s = np.arange(int((x + T + 0.05) * sr)) / sr; n = (s / C.DT) % C.NP; f = lambda w: np.interp(n, np.arange(C.NP + 1), np.r_[w, w[0]]); i = C.onward(lambda v, r: C.through(v, q.H, r), np.where(s < x, f(q.W[a]), f(q.W[b])), sr)
    g = x + np.arange(int(T / C.DT)) * C.DT; return float(C.rms1(np.interp(g, t, y) - np.interp(g, s, i)) / C.rms1(np.tile(q.level(a, b), 2)))
def closing(q, a, b, back, plant=0.0):
    """the contact that went closes again under the same chord, back s later, each at four moments: (the most the charges add(), how long after the opening, the moment, the largest plain click()). plant: V that a capacitor ahead of the last follower takes on as it closes"""
    o = []; w = []; P = C.P; x = 28 * P
    for g in back:
        for k in range(4): z = x + (round(g / P) + k / 4) * P; q.kept = (z, plant, 0.0) if plant else None; t, _, y, _ = q.run([(0.0, a), (x, b), (z, a)], z + 0.32, calm=[(0.021, x - 2 * P)]); o.append((added(q, t, y, b, a, z, 0.3), g, k)); w.append(click(q, t, y, b, a, z, 0.3))
    q.kept = None; return (*max(o), max(w))
def opening(q, a, b, plant=0.0, tau=0.0):
    """the contact goes at the loudest instant for it (tried: four moments of the chord): (the mean Clip's output is left at against the state's own, V; the worst 1 ms at the speaker against the louder steady sound's worst 1 ms; the state's own mean; click(); added(); the mean slow() s after the opening, at the moment that left most after one second, against the state's own)
    plant: V that a capacitor ahead of the last follower takes on with the opening and keeps, or loses with tau s"""
    dc, th = 0.0, 0.0; P = C.P; T = 32 * P + 1.0; st = ad = 0.0; top = (-1.0, 0); mean = lambda t, z, u: float(np.interp(u + np.arange(C.NP) * C.DT, t, z).mean())
    t, cw, *_ = q.run([(0.0, b)], T, calm=[(0.021, 26 * P)]); own = mean(t, cw, np.floor((t[-1] - 0.01) / P) * P - P); m1 = int(1e-3 / C.DT); r1 = lambda x: np.sqrt(np.convolve(x * x, np.ones(m1) / m1, "valid").max())
    for k in range(4):
        x = (28 + k / 4) * P; q.kept = (x, plant, tau) if plant else None; t, cw, y, y2 = q.run([(0.0, a), (x, b)], x + 1.0, calm=[(0.021, x - 2 * P)]); e = np.floor((t[-1] - 0.01) / P) * P; st = max(st, click(q, t, y, a, b, x, 0.95)); ad = max(ad, added(q, t, y, a, b, x, 0.95)); y = y if y2 is None else y2;
        top = max(top, (abs(mean(t, cw, e - P) - own), k)); dc = top[0]; g = x + np.arange(int(0.05 / C.DT)) * C.DT; S = q.S2 if q.amp >= 10 else q.S; th = max(th, r1(np.interp(g, t, y)) / max(r1(S[a]), r1(S[b])))
    x = (28 + top[1] / 4) * P; q.kept = (x, plant, tau) if plant else None; t, cw, *_ = q.run([(0.0, a), (x, b)], x + slow() + 0.02, calm=[(0.021, x - 2 * P)]); q.kept = None; return dc, th, own, st, ad, abs(mean(t, cw, np.floor((t[-1] - 0.01) / P) * P - P) - own)
def main():
    both = "--both" in sys.argv; P_ = [int(a) for a in sys.argv[1:] if a.isdigit()] or list(range(D.CLIP_TOP + 1)); bad = 0; Q = {amp: C.Pair(0, amp) for amp in AMPS}
    for amp, q in Q.items():
        q.still_v = 0.02   # levels to 0.8 dB, not a turn's leftover: the coupling capacitor's mean needn't stand to 1 mV
        q.steady([s for p in P_ for a, o in [lost(p, both)] for s in (a, *(x for n, x in o if not n.startswith("both")))])
    q = Q[3.0]; SL = slow(); left = []; q.steady([C.Pair.at(p) for p in range(D.CLIP_TOP + 1)]); HI, at = max((abs(q.M[C.Pair.at(p)]), p) for p in range(D.CLIP_TOP + 1)); print(f"the mean at Clip's output under the chord, contacts closed, Clip 0 to {D.CLIP_TOP}: " + ", ".join(f"{1e3 * q.M[C.Pair.at(p)]:+.0f}" for p in range(D.CLIP_TOP + 1)) + f" mV; the largest, {1e3 * HI:.0f} mV at Clip {at}, is the limit for a state with a contact open")
    a, o = lost(0); s = dict(o)["D"]; q.steady([a, s])
    for v, tau, has in ((3e-3, 0, True), (1.5e-3, 0, False), (3e-3, 2.0, False), (5e-3, 2.0, False)): z = opening(q, a, s, v, tau); ko = (z[5] > DC) != has; bad += ko; print(f"{'FAIL' if ko else 'ok  '} planted, a capacitor that takes on {1e3 * v:g} mV when Clip 0's deck D opens and {f'loses them with {tau:g} s' if tau else 'keeps them'}: {1e3 * z[0]:.2f} mV after a second, {1e3 * z[5]:.2f} after {SL:g}, limit {1e3 * DC:g}, has to {'fail' if has else 'pass'}", flush=True)
    for p in P_:
        a, o = lost(p, both)
        for nm, s in o:
            info = nm.startswith("both"); v = []
            for m in AMPS:
                try: Q[m].steady([s]); v.append(level(Q[m], s) - level(Q[m], a))
                except Exception as e: v.append(np.nan); print(f"info Clip {p}, {nm} open at {m:g} V: no steady sound to read ({str(e)[:90]})")
            v = [x for x in v if info or not np.isnan(x)]; assert len(v) == len(AMPS); ko = max(v) > LIMIT and not info; bad += ko; dc, th, own, st, ad, late = (0.0,) * 6 if s == a or info else opening(Q[3.0], a, s); big = abs(own) > HI; kd = late > DC or ad > STEP or big and st > STEP; bad += kd; left += [] if s == a or info else [(late, dc, big, p, nm, a, s)]
            print(f"{'info' if info else 'FAIL' if ko or kd else 'ok  '} Clip {p}, {nm} open: " + ", ".join(f"{x:+.2f}" for x in v) + f" dB at {', '.join(f'{m:g}' for m in AMPS)} V" + ("" if info else f"; opened under a chord: {1e3 * dc:.2f} mV off its own mean of {1e3 * own:+.1f} after a second, {1e3 * late:.2f} after {SL:g}, its worst 1 ms {th:.2f} of the louder sound's; Clip's charges add {ad:.2f} of a 3 dB step's worst 1 ms to an ideal switch's, limit {STEP:g}; beyond a clean switch {st:.2f}{f' (judged, limit {STEP:g}: its own mean is over {1e3 * HI:.0f} mV)' if big else ''}"), flush=True)
    a, o = lost(0); s = dict(o)["D"]; unit = closing(q, a, s, (0.3,), 5.0)[0] / 5
    for has, share in ((True, 1.1), (False, 0.9)): v = share * STEP / unit; c = closing(q, a, s, (0.3,), v)[0]; ko = (c > STEP) != has; bad += ko; print(f"{'FAIL' if ko else 'ok  '} planted, a capacitor that takes on {v:.2f} V when Clip 0's deck D closes again: it adds {c:.2f} of a 3 dB step, limit {STEP:g}, has to {'fail' if has else 'pass'}", flush=True)
    for late, dc, big, p, nm, a, s in left: bk = (*BACK, SL) if big or late == max(left)[0] or dc == max(x[1] for x in left) else (BACK[0], BACK[2]); c, g, k, w = closing(q, a, s, bk); ko = c > STEP or big and w > STEP; bad += ko; print(f"{'FAIL' if ko else 'ok  '} Clip {p}, {nm} closes again under the chord, {', '.join(f'{x:g}' for x in bk)} s after it opened, four moments each: Clip's charges add at most {c:.2f} ({g:g} s, moment {k}), limit {STEP:g}; beyond a clean switch {w:.2f}{' (judged too)' if big else ''}, the jump {level(q, a) - level(q, s):+.1f} dB", flush=True)
    print(f"clip_lost: {'FAIL' if bad else 'PASS'}, {bad} over at {len(P_)} positions, B and C on two contacts each   netlist {N.src_hash()}"); return bad
if __name__ == "__main__": sys.exit(1 if (wires() if "wires" in sys.argv else main()) else 0)
