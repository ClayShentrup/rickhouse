"""Every op-amp's input and output margin while playing (SPDX-License-Identifier: AGPL-3.0-or-later), 2026-12-23 (the family rule after
an ideal buffer in a sibling amp hid an input 4.4 V past its rail). Two parts:
  1. the sweep: every behavioral or ideal element at the top level of each built deck, sorted into the listed reasons below; one that
     is on no list FAILS, so a new ideal buffer cannot slip in;
  2. the margins: the published lead DI at its recorded level and +6 dB through the whole netlist on the transformer supply, at full
     Gain; per op-amp (all of them, read from the deck), both inputs against the part's common-mode range and the output against
     its swing limit (models.lib's vcml / vcmh / dhi / dlo, from the sheets), at the solver's own time points (2026-12-24).
Margins are to the range's nearer edge; negative is past it. Under 1 V is flagged.   With Reverb up the case runs twice: the first gives the tank's coil current, tools/spring.py its output (2026-12-25; noise before).
    opmargins.py [--sweep] [--cases '[[DB, KNOBS], ...]' [--di puzzle|rhythm|chorus|redrocks] [--secs 3.6] [--out opmargins.json]]   -> work/opmargins.json"""
import sys, os, re, json, shutil, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE)); sys.path[:0] = [os.path.join(ROOT, "tools"), os.path.join(ROOT, "hardware")]
import tran, di, paths, slot, spring, di_frames, design as D, netlist as N, power as PW
WHY = {
  "the regulated rails (LM317 / LM337 / LT3014B): not in the signal path; what they hide is noise and dropout (hiss model, regulators.py)":
      "VJ VP15 VN15 BP15 BN15 ELIN VLDS BLDS ELD1 ELD2 IREGJ IREGP IREGN BREGJ BREGP BREGN",
  "the mains and its winding: the source": "VTA VTB BTA BTB VMENV VPR VNR",
  "the stimulus (the pickup's EMF) and the tank's return (a recorded or silent source)": "VEMF AEMF VTK ATK VJACK AJK",
  "0 V current probes": "VISND VISPK VLED VM8",
  "the LM3886's own mute pin and undervoltage logic (SNAS091C), inside the chip": "BM8V BUV BMF BMU"}
LIST = {n: w for w, ns in WHY.items() for n in ns.split()}
def sweep():
    bad = 0
    for nm, t in (("audio, DC", N.build({})), ("audio, transformer", N.build({}, supply="xfmr")), ("audio, real rails", N.build({}, supply="xfmr", rails="real")), ("power", PW.build({}))):
        sub = False; found = []
        for l in t.splitlines():
            if l.lower().startswith(".subckt"): sub = True
            if not sub and l[:1].isalpha() and l[:1].upper() in "BEFGHSVIWA": found.append(l.split()[0])
            if l.lower().startswith(".ends"): sub = False
        un = [f for f in found if f not in LIST]; bad += len(un); print(f"sweep, {nm}: {len(found)} ideal elements, {len(un)} unlisted {un or ''}")
    return bad
def cards():
    t = open(N.MODELS).read(); out = {}
    for p, b in re.findall(r"^\.subckt (OPA\w+) .*?\n(.*?)^\.ends", t, re.S | re.M):
        out[p] = {k: float(v) for k, v in re.findall(r"\b(vcml|vcmh|dhi|dlo)=([-0-9.]+)", b)}
    return out
if __name__ == "__main__":
    bad = sweep()
    if "--sweep" in sys.argv: sys.exit(1 if bad else 0)
    C = cards(); OPS = re.findall(r"^X(\w+) (\w+) (\w+) (\w+) (\w+) (\w+) (OPA\w+)\s*$", N.build({}), re.M)
    nodes = sorted({n for o in OPS for n in o[1:4]} - {"0"}); res = []
    x = di.load_di(paths.di_file(paths.PUZZLE), 17.4, 3.6) * 1.6; x[:4800] *= np.linspace(0, 1, 4800); x = np.concatenate([np.zeros(19200), x])
    if "--di" in sys.argv: x = di_frames.segment(sys.argv[sys.argv.index("--di") + 1]); x = np.concatenate([np.zeros(19200), x])
    arg = lambda n, d: sys.argv[sys.argv.index(n) + 1] if n in sys.argv else d
    secs = float(arg("--secs", 3.6)); fo = os.path.join(ROOT, "work", arg("--out", "opmargins.json")); x = x[:19200 + int(secs * 48000)]
    hot = {"gain": 10, "treble": 10, "bass": 10, "master": 10, "sag": 0, "shade": 0}
    for db, kn in json.loads(arg("--cases", "null")) or ((0, {"gain": 10}), (0, dict(hot, clip=0)), (6, dict(hot, clip=0)), (6, dict(hot, clip=11, reverb=10, shade=10))):
        emf = di.emf_from_jack(x * 10 ** (db / 20)); tk = None
        if kn.get("reverb"):
            with slot.spice_slot(): q = tran.run_segment(emf, kn, probes=("so",), currents=("VISND",), tag="opt")
            tk = spring.tank(q["i:VISND"], 48000, D.TANK["i_rated"], D.TANK["v_rated"])
        with slot.spice_slot(): r = tran.run_segment(emf, kn, probes=nodes, tank=tk, tag="opm", points="solver")
        a = r["_raw"]; m = a["_t"] > 0.35; rg = {n: (float(a[n][m].min()), float(a[n][m].max())) for n in nodes}; rg["0"] = (0.0, 0.0); rows = []
        for nm, ip, im, o, _, _, p in OPS:
            c = C[p]; hi, lo = D.VOP - c["vcmh"], -D.VOP + c["vcml"]
            mi = min(min(hi - rg[n][1], rg[n][0] - lo) for n in (ip, im)); mo = min(D.VOP - c["dhi"] - rg[o][1], rg[o][0] + D.VOP - c["dlo"])
            rows.append({"part": "X" + nm, "type": p, "in+": rg[ip], "in-": rg[im], "out": rg[o], "in_margin": round(mi, 2), "out_margin": round(mo, 2)})
        res.append({"knobs": kn, "di_db": db, "stamp": r["_stamp"], "rows": rows}); json.dump(res, open(fo, "w"), indent=1)
        print(f"\nDI {db:+d} dB, {json.dumps(kn)}\n  {'part':>6} {'type':>8} {'in+':>16} {'out':>16} {'in margin':>10} {'out margin':>10}")
        for q in rows: print(f"  {q['part']:>6} {q['type']:>8} {q['in+'][0]:7.2f} ..{q['in+'][1]:6.2f} {q['out'][0]:7.2f} ..{q['out'][1]:6.2f} {q['in_margin']:10.2f} {q['out_margin']:10.2f}" + ("   PAST" if min(q["in_margin"], q["out_margin"]) < 0 else "   under 1 V" if min(q["in_margin"], q["out_margin"]) < 1 else ""))
    print("stamp:", res[-1]["stamp"]); sys.exit(1 if bad else 0)
