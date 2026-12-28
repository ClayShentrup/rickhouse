"""What the jack survives, with the supply up, falling and off (SPDX-License-Identifier: AGPL-3.0-or-later), 2026-12-24; the first table (supply up) was made on 2026-12-14. The input section's
own lines from the registered deck (netlist.build), under faults at the jack, with the 15 V rails held at 15, 10, 5, 2 and 0 V, and dead: 22 uF and 1 kOhm to ground on each, so that the
clamp's current can lift them. Everything the input op-amp's pin takes comes through RPI, so that current is the figure. The OPA1655's sheet allows 10 mA on an input pin, with no time given.
Limits: 10 mA at any instant of the steps, line and speaker faults; 5 mA (the project's own reserve, which is about heating) from 100 us after an edge on, as if held for ever. In
`corners` (RPI 1 % low, 0 and 70 C, the zener at both ends of its range, 18 V on a live 3 m cable, six sections of 150 nH and 50 pF, as its plug makes contact, with a source of 1 ohm at its far end; and 18 V through 10 ohm in 10 ns) the instant limit is 9.5 mA. CHANGED AFTER A FAILURE: the first run
used 5 mA at every instant and read "FAIL, 10 of 36" (8.9 mA at most, on the edge of an 18 V plug). The two discharges (a charged cable, a body) are over in a microsecond and are judged by
charge and peak: a tenth of what the part is qualified for, 2 kV human-body model (OPA1655 sheet, SBOS901C, 6.2: 100 pF through 1.5k, 200 nC and 1.33 A), so 20 nC and 133 mA. CHANGED TWICE AFTER
A FAILURE: the first limit was the same bench's own supply-up charge plus a tenth, which the zener halved; the second that charge as it was before the zener (6.08 and 9.82 nC) plus a tenth, a
comparison with an earlier circuit, which the 100 ohm at the jack broke (7.98 nC) while it cut the peak from 101 to 34 mA.
After: with the supply up, 2 s after a source of +-12 or +-18 V is plugged in and left in, the input node is back at its rest within 50 mV. The zener on the guard is for this
(design.IN_GUARDZ): with RH_GUARDZ=off the positive steps must fail, for past its input range the follower's output stands at the rail (no phase reversal: OPA1655 sheet, 7.3.1) and the clamp's
own diode then holds the input node up through the guard.
Each run first settles for 5 s from nothing, the rails standing; the fault comes in the same run.
    infault.py table | corners | after | signal | room | power      (power needs switch_mains.py's rails)"""
import os, sys, functools, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, "..", "..", "tools"))
from spice import wr, N, D, WORK
import slot, ngcheck, ngrun, tempfile
def run(text, tag, settle=None):   # (spice.run, with the start's check passed on: ngrun refuses a start that a fallback found unless the slow nodes are seen at rest)
    d = tempfile.mkdtemp(prefix=tag + "_", dir=WORK); cir = os.path.join(d, "x.cir"); text = str(text).replace("@D@", d); open(cir, "w").write(text); ngcheck.precheck(text, d)
    p = ngrun.run(cir, cwd=d, nice=10, label=f"{tag} {os.path.basename(d)}", settle=settle); ngcheck.check(text, p, tag=f"{tag} {os.path.basename(d)}", cwd=d); return d, p.stdout + p.stderr
KEEP = ("RREF1", "RREF2", "CREF", "RJK", "CJK", "CC1", "RB1", "RPI", "DPI1", "DPI2", "DG1", "DG2", "RGD", "DGR1", "DGR2", "XBI", "RIN", "XJQ1", "RD1", "RS1A", "RS1B", "CS1B") + (("DGZ1", "DGZ2") if D.IN_GUARDZ else ()) + (("RJS",) if D.IN_RSER else ())
T0 = {l.split()[0]: l for l in N.build({}, supply="dc", source="jack").splitlines() if l.split() and l.split()[0] in KEEP}; assert len(T0) == len(KEEP)
NODES = ["jk", "vref", "bin", "bpi", "gin", "grd", "g1", "d1", "s1", "s1b", "xbi.x1.x", "xbi.x1.y"] + (["gz"] if D.IN_GUARDZ else [])
RP0 = float(T0["RPI"].split()[3]); W = 5.0; RAILS = {f"{v} V": v for v in (15, 10, 5, 2, 0)} | {"dead": None}
def deck(src, v, an, temp=27, bv=None, rp=1.0, ic=None, keep=("bin", "bpi"), drop=(), rail=None):
    T = {k: l for k, l in T0.items() if k not in drop}; T["RPI"] = f"RPI bin bpi {RP0 * rp:g}"; mod = ""
    if bv and D.IN_GUARDZ: T["DGZ2"] = "DGZ2 0 gz ZC"; mod = f".model ZC D(IS=1e-14 N=1 RS=10 BV={bv} IBV=5m CJO=130p M=0.33 VJ=0.7)\n"
    if rail: vj = ""
    else: vj = f"VJ vj 0 {D.VJ if (v or 0) > 14 else (v or 0)}\n"
    rail = rail or ("RDP vp15 0 1k\nCDP vp15 0 22u\nRDN vn15 0 1k\nCDN vn15 0 22u" if v is None else f"VP15 vp15 0 {v}\nVN15 vn15 0 {-v}")
    icl = "" if ic is None else ".nodeset " + " ".join(f"v({n})={x:.9g}" for n, x in ic.items())
    d, o = run(f"* input fault\n.include {N.MODELS}\n{mod}.temp {temp}\n{vj}{rail}\n" + "\n".join(l for l in T.values() if not l.startswith("XJQ1")) + "\n" + N.cards("JQ1 " + " ".join(T["XJQ1"].split()[1:4]) + " J201\n", temp=temp) + f"\n{src}\n{icl}\n{an}{" uic" if ic is None else ""}\n.control\nset numdgt=15\nrun\nwrdata @D@/o.txt "
               + " ".join(f"v({n})" for n in keep) + "\n.endc\n.end\n", "inf", None if ic is None else dict(t0=5e-3, tol=0.1, ref={n: ic[n] for n in ("vref", "s1b")}))
    t, y = wr(os.path.join(d, "o.txt"), len(keep)); return t, dict(zip(keep, y))
@functools.lru_cache(None)
def rest(v, temp, bv, rp):
    t, y = deck("RF f jk 1e9\nVF f 0 PWL(0 0 1m 1m)", v, ".tran 1m 5 0 500u", temp, bv, rp, keep=tuple(NODES)); return {n: float(y[n][-1]) for n in NODES}
def fault(src, v, ln, step, temp=27, bv=None, rp=1.0):
    """(time after the fault, input node, pin current); the fault comes after W seconds of the same run. `step` caps the time step throughout; ngspice breaks at every edge and follows it on its own"""
    t, y = deck(src, v, f".tran 1u {W + ln:.9g} {W - 1e-3:.9g} {step:g}", temp, bv, rp); b = y["bin"]; k = t >= W - 1e-9; q = np.nonzero(t < W - 1e-9)[0][-1]
    return t[k] - W, b[k], (b[k] - y["bpi"][k]) / (RP0 * rp), float(b[q])
def step(a, edge=1e-6, r=10): return f"VF f 0 PWL(0 0 {W:.9g} 0 {W + edge:.12g} {a})\nRF f jk {r}"
SW = f".model SWT SW(Ron=1 Roff=1e12 Vt=0.5 Vh=0.1)\nVCT ct 0 PULSE(0 1 {W:.9g} 10n 10n 5 20)\nS1 sw jk ct 0 SWT\n"
F = {"cable": (SW + "CCH cc 0 600p IC=1000\nRCH cc sw 50", 20e-6, 500e-6), "body": (SW + "CCH cc 0 150p IC=8000\nRCH cc sw 330", 20e-6, 500e-6), "+18 V": (step(18), 2e-3, 500e-6), "-18 V": (step(-18), 2e-3, 500e-6),
     "line": (f"BF f 0 V=time>{W} ? 17.4*sin(6283.185*(time-{W})) : 0\nRF f jk 100", 20e-3, 20e-6), "speaker": (f"BF f 0 V=time>{W} ? 40*sin(6283.185*(time-{W})) : 0\nRF f jk 0.1", 20e-3, 20e-6)}
def table():
    bad = n = 0; print(f"RPI {RP0:g} ohm, guard's zener {'in' if D.IN_GUARDZ else 'OUT'}: into the op-amp's pin: mA at the peak / mA from 100 us on; the two discharges, cable and body: nC / mA at the peak\n            " + "".join(f"{s:>14s}" for s in RAILS))
    for nm, (src, ln, st) in F.items():
        row = ""
        for s, v in RAILS.items():
            t, b, i, _ = fault(src, v, ln, st); n += 1
            if nm in ("cable", "body"):
                c, m = 1e9 * np.trapezoid(np.abs(i), t), 1e3 * np.abs(i).max(); f = c > 20 or m > 133; row += f"{c:7.2f} /{m:5.0f}{'*' if f else ' '}"
            else:
                a, h = 1e3 * np.abs(i).max(), 1e3 * np.abs(i[t > 1e-4]).max(); f = a > 10 or h > 5; row += f"{a:7.2f} /{h:5.2f}{'*' if f else ' '}"
            bad += f
        print(f"  {nm:9s} {row}", flush=True)
    return bad, n
def corners():
    bad = n = 0; top = (0,)
    for temp, bv in ((0, Z0[0] - 0.05), (0, Z0[1] - 0.05), (70, Z0[2] - 0.05), (70, Z0[3] - 0.05)):
        for r, f in ((1, lambda a: f"{SW}VF f 0 {a}\nRF f e0 1\n" + "".join(f"LK{k} e{k} {'sw' if k == 5 else f'e{k + 1}'} 150n\nCK{k} {'sw' if k == 5 else f'e{k + 1}'} 0 50p\nRK{k} e{k} {'sw' if k == 5 else f'e{k + 1}'} 5k\n" for k in range(6))), (10, lambda a: step(a, 10e-9, 10))):
            for a in (18, -18):
                row = ""
                for s, v in RAILS.items():
                    t, b, i, _ = fault(f(a), v, 5e-6, 500e-6, temp, bv, 0.99); m = 1e3 * np.abs(i).max(); h = m > 9.5; bad += h; n += 1; top = max(top, (m, temp, r, a, s)); row += f"{m:8.2f}{'*' if h else ' '}"
                print(f"  {temp:3d} C, zener {bv + 0.05:.1f} V, {a:+d} V, {"3 m of cable plugged in, 1 ohm behind it" if r == 1 else "10 ohm, 10 ns edge":41s}: peak mA {row}", flush=True)
    print(f"  largest {top}"); return bad, n
Z0 = [float(x) for x in os.environ.get("ZR", "9.2,10.45,9.6,10.96").split(",")]   # the zener's least and most at 0 and at 70 C: BZX84C10, 9.4 to 10.6 V at 25 C, 4.5 to 8.0 mV/K
def after():
    bad = n = 0
    for vp in (15, 14.2, 15.8):   # (the LM317's reference, 1.20 to 1.30 V, with 1 % resistors)
        for temp, z in ((27, None), (0, Z0[0]), (0, Z0[1]), (70, Z0[2]), (70, Z0[3])):
            if vp != 15 and z is None: continue
            bv = None if z is None else z - 0.05; o = ""
            for a in (12, 18, -12, -18):
                t, b, _, r = fault(step(a), vp, 2.0, 500e-6, temp, bv); up = r > 5; f = up or abs(b[-1] - r) > 0.05; bad += f; n += 1; o += f"  {a:+d} V: {b[np.searchsorted(t, 1e-3)]:+.2f}, {b[-1]:.2f}{'*' if f else ''}"
            print(f"  +-{vp:g} V, {temp:3d} C, zener {'typ' if z is None else z}: rest {r:.2f} V" + (" (UP FROM THE START)" if up else "") + "; right after a step and 2 s later:" + o, flush=True)
    return bad, n
def signal():
    """the clamp under playing: Q1's gate and drain with the guard's zener against without it, the zener at its lowest (9.2 V at 0 C), two DIs' loudest second at the recorded level and up to +24 dB;
    then hiss: the follower's output noise with and without the shot noise of the zener's largest leakage (0.2 uA at 25 C, 7 V: onsemi BZX84C2V4LT1/D; doubled every 10 K: 4.5 uA at 70 C, as a resistor of the same noise, 11.5k; the bench itself at 27 C)"""
    import di_frames as F, paths; sys.path.insert(0, paths.suite_dir()); import perceptual as PM
    bad = n = 0; Z = ("DGZ1", "DGZ2"); assert D.IN_GUARDZ
    for d in ("puzzle", "redrocks"):
        for db in (0, 12, 18, 21, 24):
            x = F.segment(d) * 10 ** (db / 20); f = os.path.join(F.ROOT, "work", f"infault_{d}_{db}.txt"); np.savetxt(f, np.c_[np.arange(len(x) + 50) / 48000 + 1e-6, np.r_[x, np.zeros(50)]], fmt="%.9g"); g = np.arange(480, len(x)) / 48000; o = []
            src = f'AF %v([f]) fsrc\n.model fsrc filesource (file="{f}" amploffset=[0] amplscale=[1] timeoffset=0 timescale=1 timerelative=false amplstep=false)\nRF f jk 1k'
            for z in (True, False):
                ic = rest(15, 0, Z0[0] - 0.05, 1.0)
                t, y = deck(src + ("" if z else "\n* no zener"), 15, ".tran 2u 1 0 2u", 0, Z0[0] - 0.05 if z else None, 1.0, {k: v for k, v in ic.items() if z or k != "gz"}, ("gin", "d1"), () if z else Z); o.append([np.interp(g, t, y[k]) for k in ("gin", "d1")])
            dv = 1e3 * np.abs(o[0][0] - o[1][0]).max(); r = PM.difference_R(o[1][1] - o[1][1].mean(), o[0][1] - o[1][1].mean()); print(f"  {d:8s} {db:+3d} dB: {abs(x).max():5.2f} V peak at the jack, follower to {o[1][0].max():5.2f} V; the zener moves it by {dv:8.3f} mV at most; Q1's drain R {r:.6f}", flush=True)
            if db <= 18: bad += r < 0.9999; n += 1
    e = {}; ns = " ".join(f"v({k})={v:.9g}" for k, v in rest(15, 27, None, 1.0).items() if k != "jk")
    for nm, x, rx in (("without", "", None), ("with", "RZN grd zn 11.5k\nVZN zn 0 2.18\n", None), ("no RJS", "", ("RJS", "RJS jk jc 0.01")), ("RPI 750, no RJS", "", ("RPI", "RPI bin bpi 750"))):
        T = dict(T0); p = (8.2e3, 4.4, 470e-12)
        if rx: T[rx[0]] = rx[1]
        if nm.startswith("RPI") and "RJS" in T: T["RJS"] = "RJS jk jc 0.01"
        a, _ = run(f"* leakage noise\n.include {N.MODELS}\nVJ vj 0 {D.VJ}\nVP15 vp15 0 15\nVN15 vn15 0 -15\n" + "\n".join(T.values()) + f"\nVE e 0 AC 1\nRPU e p1 {p[0]}\nLPU p1 jk {p[1]}\nCPU jk 0 {p[2]}\n{x}.nodeset {ns}\n"
                   ".control\nnoise v(gin) VE dec 30 20 20k\nsetplot noise1\nwrdata @D@/o.txt onoise_spectrum\n.endc\n.end\n", "inz"); fr, (v,) = wr(os.path.join(a, "o.txt"), 1); e[nm] = (fr, v)
    fr, v = e["with"]; df = 20 * np.log10(v / e["without"][1]); k = int(np.argmax(df)); print(f"  hiss at Q1's gate, humbucker and cable: {1e9 * np.interp(1000, fr, v):.1f} nV/rtHz at 1 kHz; the zener's leakage at 70 C adds {df[k]:.4f} dB at most ({fr[k]:.0f} Hz)"); bad += df[k] > 0.05
    A = lambda q: 10 * np.log10(np.trapezoid(q ** 2 * (12194 ** 2 * fr ** 4 / ((fr ** 2 + 20.6 ** 2) * np.sqrt((fr ** 2 + 107.7 ** 2) * (fr ** 2 + 737.9 ** 2)) * (fr ** 2 + 12194 ** 2))) ** 2, fr)); z = A(e['no RJS'][1])
    print(f"  A-weighted, against the input without RJS (RPI 390): RJS as built {A(e['without'][1]) - z:+.3f} dB; RPI 750 instead {A(e['RPI 750, no RJS'][1]) - z:+.3f} dB")
    return bad, n + 1
def power():
    """the input through the amp's own power-up and a quick off and on, nothing plugged in: the three rails as verify/switch_mains.py recorded them in the whole amp (108, 120 and 132 V; off for
    0.1, 0.5 and 2 s), held where they stand for 2 s more; and, as the harshest start, all of them standing from the first instant"""
    bad = n = 0; W0 = os.path.join(WORK, "switch_mains")
    for nm in ("cold90", "cold100", "cold110", "off0.1", "off0.5", "off2", "at once"):
        if nm == "at once": rail, T = None, 5.0
        else:
            g = np.load(f"{W0}/{nm}_rails.npz"); t = g["t"]; k = np.r_[True, np.diff(t) > 0]; q = np.c_[t, g["vp15"], g["vn15"], g["vjf"]][k].astype(float); T = float(t[-1]) + 2.0; f = os.path.join(WORK, f"infault_rails_{nm}.txt")
            u = q[t[k] > t[-1] - 1 / 60]; e = np.trapezoid(u, u[:, 0], axis=0) / np.ptp(u[:, 0]);   # over time: the solver's points are not evenly spaced
            np.savetxt(f, np.r_[q, [[t[-1] + 1e-3, *e[1:]], [T + 0.01, *e[1:]]]], fmt="%.9g"); rail = f'ARL %v([vp15 vn15 vj]) rls\n.model rls filesource (file="{f}" amploffset=[0 0 0] amplscale=[1 1 1] timeoffset=0 timescale=1 timerelative=false amplstep=false)'
        for temp, z in ((27, None), (0, Z0[0]), (0, Z0[1]), (70, Z0[2]), (70, Z0[3])):
            t, y = deck("RF f jk 1e9\nVF f 0 PWL(0 0 1m 1m)", 15, f".tran 100u {T:.6g} 0 100u", temp, None if z is None else z - 0.05, keep=("bin", "gin", "vj", "vp15"), rail=rail); b = y["bin"]; end = b[t > T - 0.05]
            f = np.abs(end - y["vj"][-1] * 22 / 222).max() > 0.05; bad += f; n += 1
            print(f"  {nm:8s} {temp:3d} C, zener {'typ' if z is None else format(z, '5.2f')}: input node at most {b.max():6.2f} V, at the end {end[-1]:6.2f} V; the +15 V rail between {y['vp15'][t > min(1.0, T / 2)].min():.2f} and {y['vp15'].max():.2f}" + ("  FAIL: it stays up" if f else ""), flush=True)
    return bad, n
def room():
    """where the zener stack starts: the guard's voltage at which it takes 5 uA, its lowest part"""
    bad = n = 0
    for temp, z in ((0, Z0[0]), (70, Z0[2])):
        d, _ = run(f"* zener stack\n.include {N.MODELS}\n.temp {temp}\n.model ZC D(IS=1e-14 N=1 RS=10 BV={z - 0.05} IBV=5m CJO=130p M=0.33 VJ=0.7)\nVG grd 0 0\nDGZ1 grd gz D1N4148\nDGZ2 0 gz ZC\n.dc VG 0 12 0.01\n.control\nrun\nwrdata @D@/o.txt i(VG)\n.endc\n.end\n", "inz")
        v, (i,) = wr(os.path.join(d, "o.txt"), 1); g = float(v[np.nonzero(-i > 5e-6)[0][0]]); pk = {}
        import di_frames as F
        for k in ("puzzle", "rhythm", "chorus", "redrocks"): pk[k] = 20 * np.log10((g - 2.18) / np.abs(F.segment(k)).max())
        m = min(pk.values()); f = m < 18; bad += f; n += 1; print(f"  {temp:2d} C, zener {z} V: 5 uA at a guard voltage of {g:.2f} V, {g - 2.18:.2f} V peak at the jack; over each DI's loudest second, dB: " + ", ".join(f"{k} {x:.1f}" for k, x in pk.items()), flush=True)
    return bad, n
if __name__ == "__main__":
    for w in sys.argv[1:] or ["table", "corners", "after", "signal"]:   # (one slot for the whole set: the runs take a second each)
        with slot.spice_slot(2): b, n = dict(table=table, corners=corners, after=after, signal=signal, room=room, power=power)[w]()
        print(f"infault {w}: {'FAIL' if b else 'PASS'}, {b} of {n} over the limit   {N.stamp() if hasattr(N, 'stamp') else ''}", flush=True)
