"""(2026-12-16, the design review's load question) the LM3886's noise gain against the load, with a series output L || R between the chip
(after the Zobel and the voltage feedback's take-off) and the speaker jack: TI SNAS091C p. 21, "Reactive Loading": "a 10 ohm
resistor in parallel with a 0.7 uH inductor". The current feedback's foot is the top of the 0.22 ohm sense resistor in the load's
return, so above the audio band the L cuts the load current, and with it the current feedback's share of the feedback fraction,
whatever is plugged in.
Rows: GBW 2 MHz (the sheet's minimum) and 8 MHz (typical; the macro's), each load, each L. Per row: the macro's loop crossover and phase
margin; f20, where the loop gain is 20 dB (a decade below crossover); the least noise gain from f20 to 10 x crossover; the feedback
fraction's phase at crossover (what the load's share costs the margin).
KEPT CHECK (2026-12-16, the design review; moved from the work area 2026-12-16), with outvoice.py and outwin2.py: the output network.
Rerun when anything between the infrasonic stage and the jack changes. The kept row set is "final": every load's least noise gain at
8 and 2 MHz on the tree's circuit (the coil and its correction, design.py's defaults), each at or above 10.
    python hardware/verify/outlr.py final                       (the kept rows; needs design.PA_OUT and PAHP_SHELF: the defaults)
    python hardware/verify/outlr.py screen | screen2 | rows | voice | size | fit | fitsk     (the sizing studies; OLR_* env below)
The studies add their own L || R in front of the speaker, so they build on the circuit without the coil: run them with RH_PAOUT=off
(on the default the coil would be fitted twice). Writes nothing but a gbw-edited copy of spice/models.lib in the system temp folder."""
import sys, os, re, json, tempfile, numpy as np
from kept_common import D, N, S, K
LOADS = {"speaker": None, "open": "RLOAD spa sk 1e9", "0R": "RLOAD spa sk 1e-3", "2R": "RLOAD spa sk 2", "4R": "RLOAD spa sk 4",
         "8R": "RLOAD spa sk 8", "8R+1n": "RLOAD spa sk 8\nCCAB spa sk 1n", "8R+10n": "RLOAD spa sk 8\nCCAB spa sk 10n",
         "8R+100n": "RLOAD spa sk 8\nCCAB spa sk 100n", "spk+100n": "CCAB spa sk 100n"}
SPK = ("RSRE ", "LSL1 ", "LSL2 ", "RSL2 ", "RSES ", "LSES ", "CSES ")
_MOD = {}
DCR = float(os.environ.get("OLR_DCR", "1e-6"))   # the inductor's DC resistance (in series with L, inside the parallel R)
def models(gbw):
    if gbw not in _MOD:
        s = open(N.MODELS).read(); a = ".subckt LM3886 inp inn out vcc vee\nX1 inp inn out vcc vee OPAMP gbw=8e6"; assert s.count(a) == 1   # (2026-12-24: the card has corner copies now)
        p = os.path.join(tempfile.gettempdir(), f"rickhouse_models_gbw{gbw:g}.lib"); open(p, "w").write(s.replace(a, a.replace("gbw=8e6", f"gbw={gbw:g}"))); _MOD[gbw] = p
    return _MOD[gbw]
def net(kn, load, lr, gbw, rs=None, rf=None, rg=None):
    t = N.build(dict(D.DEFAULTS, **kn), supply="dc").replace(f".include {N.MODELS}", f".include {models(gbw)}")
    if lr:
        L, R = lr; assert t.count("VISPK po spa 0") == 1
        t = t.replace("VISPK po spa 0", f"VISPK po spj 0\nLOUT spj slx {L:g}\nRLDC slx spa {DCR:g}\nROUT spj spa {R:g}")
    if load != "speaker":
        lines = [l for l in t.split("\n") if not l.startswith(SPK)]
        if load.startswith("spk"): lines = t.split("\n")
        ld = LOADS[load].replace(" spa ", " spj ") if getattr(D, "PA_OUT", None) else LOADS[load]   # (the staged L: the jack is spj)
        t = N.Deck("\n".join(lines)) + "\n" + ld + "\n"
    for nm, v in (("RSNS sk 0", rs), ("RPF po pn", rf), ("RPG pn pg", rg)):
        if v is not None: t = N.swap(t, rf"^{nm} \S+", f"{nm} {v:g}")
    return t
def stab(load, lr, gbw, kn={}):
    t = net(kn, load, lr, gbw).replace("XPA pinp pn po vps vns LM3886", "XPA pinp pnx po vps vns LM3886\nVINJ pnx pn DC 0 AC 1").replace("VEMF emf 0 DC 0 AC 1", "VEMF emf 0 DC 0")
    t += "\n.ac dec 100 1 100Meg\n.control\nrun\nlet t = -v(pn)/v(pnx)\nlet b = v(pn)/v(po)\nwrdata @D@/l.txt mag(t) cph(t) mag(b) cph(b)\n.endc\n.end\n"
    with K.spice_slot(n=3): d, o = S.run(t, "olr")
    f, (tm, tp, bm, bp) = S.wr(d + "/l.txt", 4)
    tp = (np.degrees(tp) % 360) - 360; k = np.flatnonzero((tm[:-1] > 1) & (tm[1:] <= 1))[-1]; fc, pm = f[k], 180 + tp[k]
    k20 = np.flatnonzero((tm[:-1] > 10) & (tm[1:] <= 10))[-1]; f20 = f[k20]
    b = (f >= f20) & (f <= 10 * fc); ng = 1 / bm
    bph = (np.degrees(bp[k]) + 180) % 360 - 180
    return dict(fc=fc, pm=pm, f20=f20, ngmin=float(ng[b].min()), fmin=float(f[b][np.argmin(ng[b])]), ngfc=float(ng[k]), bph=float(bph))
def line(load, lr, gbw):
    r = stab(load, lr, gbw)
    return (f"  GBW {gbw/1e6:g} MHz  L {('%g uH || %g' % (lr[0]*1e6, lr[1])) if lr else 'none':14s} {load:9s} crossover {r['fc']/1e3:6.0f} kHz, "
            f"phase margin {r['pm']:5.1f} | from f20 {r['f20']/1e3:5.1f} kHz to 10x crossover: least noise gain {r['ngmin']:6.2f} (at {r['fmin']/1e3:6.0f} kHz), "
            f"at crossover {r['ngfc']:5.2f}; feedback fraction's phase at crossover {r['bph']:+5.1f} deg | {'ok' if r['ngmin'] >= 10 else 'UNDER 10'}"), r
if __name__ == "__main__":
    if sys.argv[1] == "screen":
        Ls = [None] + [(l * 1e-6, float(os.environ.get("OLR_R", "10"))) for l in (0.7, 4.7, 10, 22, 47)]
        for gbw in (2e6, 8e6):
            for lr in Ls:
                for load in ("0R", "2R", "4R", "8R+100n"):
                    print(line(load, lr, gbw)[0], flush=True)
    if sys.argv[1] == "screen2":
        for R in (10.0, 22.0):
            for l in (33, 39, 47):
                for gbw in (2e6, 8e6):
                    for load in ("0R", "2R", "4R", "8R+100n"):
                        print(line(load, (l * 1e-6, R), gbw)[0], flush=True)
FV = (62, 125, 250, 500, 1000, 2000, 4000, 8000, 10000)
def voice(lr, gbw, **tol):
    """the response into the speaker (V across its terminals, pickup EMF in) and the output impedance at the jack (1 A into it, the
    input at AC ground; the speaker removed), at FV"""
    jk = "spj" if getattr(D, "PA_OUT", None) else "spa"
    t = net({}, "speaker", lr, gbw, **tol) + f"\n.ac dec 100 20 20k\n.control\nrun\nwrdata @D@/r.txt mag(v({jk})-v(sk))\n.endc\n.end\n"
    with K.spice_slot(n=3): d, o = S.run(t, "olrv")
    f, (h,) = S.wr(d + "/r.txt", 1)
    z = net({}, "open", lr, gbw, **tol).replace(f"RLOAD {jk} sk 1e9", f"IZ sk {jk} DC 0 AC 1").replace("VEMF emf 0 DC 0 AC 1", "VEMF emf 0 DC 0")
    z += f"\n.ac dec 100 20 20k\n.control\nrun\nwrdata @D@/z.txt mag(v({jk})-v(sk))\n.endc\n.end\n"
    with K.spice_slot(n=3): d, o = S.run(z, "olrz")
    fz, (zz,) = S.wr(d + "/z.txt", 1)
    return np.array([np.interp(x, f, 20 * np.log10(h)) for x in FV]), np.array([np.interp(x, fz, zz) for x in FV])
if __name__ == "__main__" and sys.argv[1] == "voice":
    L = (float(os.environ.get("OLR_L", "47e-6")), float(os.environ.get("OLR_R", "10")))
    ref, zref = voice(None, 8e6)
    print("frequencies " + " ".join(f"{x:>7g}" for x in FV))
    print("today (8 MHz): Zout " + " ".join(f"{x:7.2f}" for x in zref) + " ohm")
    def row(nm, h, z): print(f"{nm:48s} dB " + " ".join(f"{x:+7.3f}" for x in h - ref) + " | Zout " + " ".join(f"{x:7.2f}" for x in z), flush=True)
    for nm, a in (("today, 2 MHz chip", (None, 2e6)), (f"L {L[0]*1e6:g} uH || {L[1]:g}, 8 MHz", (L, 8e6)), (f"L {L[0]*1e6:g} uH || {L[1]:g}, 2 MHz", (L, 2e6))):
        h, z = voice(*a); row(nm, h, z)
    for rs, rf, rg in ((1.01, 1.01, 0.99), (0.99, 0.99, 1.01), (1.01, 0.99, 1.01), (0.99, 1.01, 0.99)):
        h, z = voice(None, 8e6, rs=0.22 * rs, rf=20e3 * rf, rg=1e3 * rg); row(f"1 % tolerance: Rsense x{rs}, Rf x{rf}, Rg x{rg}", h, z)
if __name__ == "__main__" and sys.argv[1] == "rows":
    L = (float(os.environ.get("OLR_L", "47e-6")), float(os.environ.get("OLR_R", "10")))
    for gbw in (8e6, 2e6):
        for lr in (None, L):
            for load in LOADS: print(line(load, lr, gbw)[0], flush=True)
if __name__ == "__main__" and sys.argv[1] == "size":
    for nm, l, dcr in ((("Jantzen 000-0060 30 uH 14 AWG", 30e-6, 0.040),) if os.environ.get("OLR_SIZE60") else (("Jantzen 000-1804 25 uH 18 AWG", 25e-6, 0.060), ("Jantzen 000-0949 30 uH 17 AWG", 30e-6, 0.049), ("Jantzen 000-0171 33 uH 18 AWG", 33e-6, 0.070))):
        DCR = dcr * (0.875 if os.environ.get("OLR_SIZE60") else 1.0)   # (000-0060: DCR at 0.035, its floor)
        for tol in ((0.97, 1.03) if os.environ.get("OLR_SIZE60") else (0.99, 1.01)):
            for load in LOADS:
                txt, r = line(load, (l * tol, 10.0), 2e6)
                print(f"{nm} x{tol}: " + txt.strip(), flush=True)
FD = np.geomspace(62, 10000, 40)
def resp(lr, gbw, shelf=None, load="speaker", dcr=None, sk=None):
    """the response into the load (dB, V across it, pickup EMF in) at FD; shelf = (Rc, Cc): a series R + C across RPG (pn to pg)"""
    global DCR
    if dcr is not None: DCR = dcr
    t = net({}, load, lr, gbw)
    if shelf: t = t.replace("RPG pn pg", f"RSH pn psh {shelf[0]:g}\nCSH psh pg {shelf[1]:g}\nRPG pn pg", 1)
    if sk:   # (the alternative ahead of the chip) the infrasonic stage's op-amp as a shelving non-inverting stage: Rf2 out -> -in, Rg2 + Cg2 -in -> 0
        a = "XPH pin pho pho vp15 vn15 OPA2140"; assert t.count(a) == 1
        t = t.replace(a, f"XPH pin phn pho vp15 vn15 OPA2140\nRPHF pho phn {sk[0]:g}\nRPHG phn phg {sk[1]:g}\nCPHG phg 0 {sk[2]:g}")
    jk = "spj" if getattr(D, "PA_OUT", None) else "spa"
    t += f"\n.ac dec 100 20 20k\n.control\nrun\nwrdata @D@/r.txt mag(v({jk})-v(sk))\n.endc\n.end\n"
    with K.spice_slot(n=3): d, o = S.run(t, "olrr")
    f, (h,) = S.wr(d + "/r.txt", 1)
    return np.interp(FD, f, 20 * np.log10(h))
if __name__ == "__main__" and sys.argv[1] == "fit":
    L = (float(os.environ.get("OLR_L", "33e-6")), 10.0); dcr = float(os.environ.get("OLR_DCR", "0.07"))
    ref = resp(None, 8e6, dcr=dcr); base = resp(L, 8e6, dcr=dcr)
    print(f"L {L[0]*1e6:g} uH (DCR {dcr}) || 10, no correction: max |diff| {np.abs(base - ref).max():.3f} dB; at 1k {np.interp(1000, FD, base - ref):+.3f}, 10k {base[-1] - ref[-1]:+.3f}", flush=True)
    best = []
    for rc in (6.8e3, 10e3, 15e3, 22e3, 33e3, 47e3):
        for cc in (1e-9, 2.2e-9, 4.7e-9, 10e-9, 22e-9):
            h = resp(L, 8e6, (rc, cc), dcr=dcr); e = np.abs(h - ref).max(); best.append((e, rc, cc))
            print(f"  shelf {rc:g} + {cc:g}: max |diff| {e:.3f} dB (1k {np.interp(1000, FD, h - ref):+.3f}, 10k {h[-1] - ref[-1]:+.3f})", flush=True)
    best.sort(); print("best", best[:5])
if __name__ == "__main__" and sys.argv[1] == "fitsk":
    L = (float(os.environ.get("OLR_L", "33e-6")), 10.0); dcr = float(os.environ.get("OLR_DCR", "0.07"))   # (2026-12-16: env for the re-rated coil)
    RGS = [float(x) for x in os.environ.get("OLR_RGS", "22e3,27e3,33e3").split(",")]; CS = [float(x) for x in os.environ.get("OLR_CS", "3.3e-9,4.7e-9,6.8e-9,10e-9").split(",")]
    ref = resp(None, 8e6, dcr=dcr); ref2 = resp(None, 2e6, dcr=dcr); res = []
    for rf2 in (1000.0,):
        for rg2 in RGS:
            for c in CS:
                h = resp(L, 8e6, dcr=dcr, sk=(rf2, rg2, c)) - ref; h2 = resp(L, 2e6, dcr=dcr, sk=(rf2, rg2, c)) - ref2
                e = max(np.abs(h).max(), np.abs(h2).max()); res.append((e, rf2, rg2, c))
                print(f"  stage shelf {rf2:g} / {rg2:g} + {c:g}: max |diff| {e:.3f} dB (1k {np.interp(1000, FD, h):+.3f}, 10k {h[-1]:+.3f})", flush=True)
    res.sort(); print("best", res[:3])
if __name__ == "__main__" and sys.argv[1] == "final":
    # run with RH_PAOUT=on RH_PAHP=staged: every stability row (both bandwidths) on the staged netlist, then the voice rows against today's
    assert D.PA_OUT and D.PAHP_SHELF
    for gbw in (8e6, 2e6):
        for load in LOADS: print(line(load, None, gbw)[0], flush=True)
