"""The engine's values, read from the circuit (SPDX-License-Identifier: AGPL-3.0-or-later).

    python tools/gen_engine_values.py            writes source/dsp/RickhouseValues.h
    python tools/gen_engine_values.py --check    exits 1 if the header differs from what the netlist gives now

Every value comes from the deck hardware/spice/netlist.py builds (so computed parts and E96 rounding are the deck's own), from its
model cards and, for the regulators' draw, from its operating point (ngspice). What the engine was written against is the deck's
topology: every element's name, nodes and model. A changed topology stops this script; the engine then needs work, not new numbers.
Needs numpy, scipy and ngspice."""
import hashlib, os, re, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path[:0] = [os.path.join(ROOT, "hardware", "spice"), os.path.join(ROOT, "tools")]
OUT = os.path.join(ROOT, "source", "dsp", "RickhouseValues.h")
TOPOLOGY = "3b0144aba55023f4"
for k in list(os.environ):
    if k.startswith("RH_") and k not in ("RH_DI_DIR", "RH_SUITE_DIR", "RH_WORK"): sys.exit(f"gen_engine_values: {k} is set; the engine is generated from the circuit without overrides")
import netlist as N, design as D

SUF = {"meg": 1e6, "k": 1e3, "m": 1e-3, "u": 1e-6, "n": 1e-9, "p": 1e-12, "f": 1e-15}
def num(s):
    m = re.fullmatch(r"([-+]?[0-9.]+(?:[eE][-+]?\d+)?|[-+]?\.\d+(?:[eE][-+]?\d+)?)(meg|[kmunpf])?[a-zA-Z]*", s.strip(), re.I); assert m, s
    return float(m.group(1)) * SUF.get((m.group(2) or "").lower(), 1.0)
def elements(kn):
    """name -> (nodes and model, value or None)"""
    e = {}
    for l in N.build(kn, source="jack", supply="xfmr").splitlines():
        t = l.split()
        if not t or t[0][0] in "*.+": continue
        n = t[0]; c = n[0].upper(); assert n not in e, n
        if c in "RCLI": e[n] = (t[1:3], num(t[3]))
        elif c == "V": e[n] = (t[1:3], None if "SIN" in l or "AC" in l else num(t[-1]))
        else: e[n] = (t[1:], None)
    return e
def params(text): return {k: num(v) for k, v in re.findall(r"(\w+)\s*=\s*([-+]?[0-9.]+(?:[eE][-+]?\d+)?[a-zA-Z]*)", text)}
def model(name):
    t = open(N.MODELS).read() + open(os.path.join(N.HERE, "opamp_macro.lib")).read()
    m = re.search(rf"^\.model {name} \w+\((.*(?:\n\+.*)*)\)", t, re.M); assert m, name
    return {k.lower(): v for k, v in params(m.group(1).replace("\n+", " ")).items()}
def j201():
    """the measured J201 (J201MX: Parker-Skellern channel, the vendor card's junctions) from models.lib"""
    t = open(N.MODELS).read(); m = re.search(r"^\.subckt J201MX d g s\n(.*?)^\.ends J201MX", t, re.M | re.S); assert m, "no J201MX in " + N.MODELS
    b = m.group(1).replace("\n+", " "); c = {k.lower(): v for k, v in params(re.search(r"^\.model J201MXC NJF\((.*)\)", b, re.M).group(1)).items()}
    assert c["level"] == 2 and c["p"] == c["q"] == 2 and c["mvst"] == 0 and c["cgs"] == c["cgd"] == 0 and c["is"] <= 1e-30, c
    d = [{k.lower(): v for k, v in params(re.search(rf"^\.model {n} D\((.*)\)", t, re.M).group(1)).items()} for n in ("J201XGS", "J201XGD")]; assert all(d[0][k] == d[1][k] for k in d[0] if k != "cjo")
    c.update(rd=num(re.search(r"^Rd d di (\S+)", b, re.M).group(1)), rs=num(re.search(r"^Rs s si (\S+)", b, re.M).group(1)), gate=d[0], cgs=d[0]["cjo"], cgd=d[1]["cjo"]); return c
def opamp(name):
    t = open(N.MODELS).read(); m = re.search(rf"^\.subckt {name} .*?\nX1 (.*)$", t, re.M); assert m, name
    return params(m.group(1))

def tank_lines(f):
    """tools/spring.py's tank as filters, for the rates the engine runs it at: per spring the loops' delays and gains, the wide-band chirps' level, the level fixed by the coils' ratings"""
    import numpy as np, spring as S
    from scipy.signal import ellip, butter, sosfilt
    Td, fc, M1, a1, M2, a2, dec, out = 0.056, 4300.0, 100, 0.62, 200, -0.6, 2.4, []
    o = ["", "// the spring tank (tools/spring.py): three springs, each a loop of stretched all-passes and one of plain all-passes",
         "struct TankDesign { double rate; int stretch; double frac; int low[3], high[3]; double gain[3], wide[3], level; double lp[5][5], hp[5]; };",
         f"inline constexpr int kTankLow = {M1}, kTankHigh = {M2}; inline constexpr double kTankA1 = {f(a1)}, kTankA2 = {f(a2)}, kTankWideLoop = -0.77;", "inline constexpr TankDesign kTank[3] = {"]
    # stretch: z^-stretch, followed by (frac + z^-1)/(1 + frac z^-1) unless frac is 0
    for sr in (44100, 48000, 64000):
        n = int(3.5 * sr); K = S.stretch(sr); lo, hi, g, wd = [], [], [], []; lp = ellip(10, 0.5, 60, fc, fs=sr, output="sos"); hp = butter(2, 40, "hp", fs=sr, output="sos")
        imp = np.zeros(n); imp[0] = 1; C = S._ap_cascade(imp, a1, K, M1); H = S._ap_cascade(imp, a2, 1, M2); N2 = 1 << int(np.ceil(np.log2(2 * n))); w = np.fft.rfftfreq(N2, 1 / sr) * 2 * np.pi / sr; FC, FH = np.fft.rfft(C, N2), np.fft.rfft(H, N2)
        for q in (0.96, 1.0, 1.04):
            t = Td * q; d = int(round(t * sr)); dh = int(round(0.43 * t * sr)); gg = 10 ** (-3 * t / dec); lf = sosfilt(lp, np.fft.irfft(FC / (1 - gg * FC * np.exp(-1j * w * d)), N2)[:n]); hf = np.fft.irfft(FH / (1 + 0.77 * FH * np.exp(-1j * w * dh)), N2)[:n]
            lo.append(d); hi.append(dh); g.append(gg); wd.append(S.wide_gain(lf, hf, sr))
        k = S.level(S.tank_ir(sr), sr, D.TANK['i_rated'], D.TANK['v_rated'])
        b = lambda s: "{" + ", ".join(f"{x:.15g}" for x in (s[0], s[1], s[2], s[4], s[5])) + "}"
        o.append(f"    {{{f(sr)}, {K[0]}, {f(K[1] or 0.0)}, {{{', '.join(map(str, lo))}}}, {{{', '.join(map(str, hi))}}}, {{{', '.join(f(x) for x in g)}}}, {{{', '.join(f(x) for x in wd)}}}, {f(k)},\n     {{" + ",\n      ".join(b(x) for x in lp) + "}, " + b(hp[0]) + "},")
    return o + ["};"]
def track(q):
    """a tone knob's taper, % of the track at 0, 1 .. 10; a pot the design gives no taper is linear"""
    return D.TONE_TAPER.get(q, tuple(10.0 * i for i in range(11)))
def slopes(y):
    """scipy's monotone cubic (PCHIP) through y at 0, 1 .. 10: its slopes"""
    from scipy.interpolate import PchipInterpolator
    return [float(v) for v in PchipInterpolator(range(11), y)(range(11), 1)]
def q2_bias():
    """what Q2's bias follower holds at its output (V): from the deck's operating point, with the trimmer where the design has it"""
    import subprocess, tempfile
    with tempfile.TemporaryDirectory() as d:
        p = os.path.join(d, "q2.cir"); open(p, "w").write(N.build({}, source="jack", supply="dc").rstrip("\n") + "\n.control\nop\nprint v(q2e) v(d2)\n.endc\n.end\n")
        r = subprocess.run(["ngspice", "-b", p], capture_output=True, text=True, timeout=300)
    v = {k: float(x) for k, x in re.findall(r"^\s*v\((q2e|d2)\)\s*=\s*([-+0-9.eE]+)", r.stdout, re.M | re.I)}; assert r.returncode == 0 and set(v) == {"q2e", "d2"}, r.stdout[-400:] + r.stderr[-400:]
    assert abs(v["d2"] - D.Q2_TRIM["vd"]) < 0.05, f"Q2's drain rests at {v['d2']} V, the design's trimmer sets {D.Q2_TRIM['vd']}"; return v["q2e"]
def main(check):
    el = elements({}); steps = [elements({"clip": k}) for k in range(D.CLIP_TOP + 1)]
    allnames = {}
    for e in [el] + steps:
        for n, (nodes, _) in e.items(): assert allnames.setdefault(n, nodes) == nodes, n
    topo = hashlib.sha256("\n".join(f"{n} {' '.join(allnames[n])}" for n in sorted(allnames)).encode()).hexdigest()[:16]
    if topo != TOPOLOGY:
        sys.exit(f"gen_engine_values: the circuit's topology is {topo}, the engine was written against {TOPOLOGY}. An element, a node or a model has changed: "
                 "change the engine to match, then set TOPOLOGY.")
    f = lambda v: f"{v:.10g}" if ("e" in f"{v:.10g}" or "." in f"{v:.10g}") else f"{v:.10g}.0"
    o = ["// Generated by tools/gen_engine_values.py from hardware/spice/design.py, netlist.py and models.lib. Do not edit.",
         "// SPDX-License-Identifier: AGPL-3.0-or-later", "#pragma once", "", "namespace rickhouse::values {",
         f'inline constexpr const char* kNetlist = "{N.src_hash()}";   // netlist.src_hash()', "", "// the deck's own names (ohms, farads, henries, volts, amperes)"]
    pots = {"GAIN1", "GAIN2", "TRB", "SHD", "REV1", "MST1", "MST2"}; clipd = {"RPDX", "RS1AF", "RS1X", "RS1DT"}; knobbed = {"RBAS", "RDPA", "RDPB", "RREV2"}
    for n, (nodes, v) in el.items():
        m = re.fullmatch(r"R(\w+)([AB])", n)
        if v is None or (m and m.group(1) in pots) or n in clipd or n in knobbed: continue
        o.append(f"inline constexpr double {n} = {f(v)};   // {' '.join(nodes)}")
    o.append(f"inline constexpr double kQ2Bias = {f(q2_bias())};   // Q2\'s bias at the follower\'s output (volts), from the operating point")
    o += ["", "// the pots: totals (ohms), the end resistance, Treble's and Bass's tapers at knob 0 to 10 (part of the track) with the cubic's slopes, the knobs' defaults",
          f"inline constexpr double kPotGain = {f(D.GAIN_POT)}, kPotTreble = {f(D.STACK['Pt'])}, kPotBass = {f(D.STACK['Pb'])}, kPotShade = {f(D.SHADE['pot'])}, kPotSag = {f(D.SAG['Pot'])}, "
          f"kPotMaster = {f(D.MASTER_POT)}, kPotReverb = {f(D.REV['Pot'])};", f"inline constexpr double kPotEnd = {f(N.RMIN)};",
          *(f"inline constexpr double kTaper{q.title()}[11] = {{{', '.join(f(v / 100) for v in track(q))}}}, kSlope{q.title()}[11] = {{{', '.join(f(v / 100) for v in slopes(track(q)))}}};" for q in ("treble", "bass")),
          "namespace defaults { inline constexpr double " + ", ".join(f"{k} = {f(v)}" for k, v in D.DEFAULTS.items()) + "; }", "",
          "// Clip's switch, positions 0 to kClipTop: the pad (deck A), the share stage's feedback (deck B), the drive (deck C), the divider (deck D)",
          f"inline constexpr int kClipTop = {D.CLIP_TOP};"]
    for n in ("RPDX", "RS1X", "RS1AF", "RS1DT"):
        o.append(f"inline constexpr double {n}[{D.CLIP_TOP + 1}] = {{{', '.join(f(s[n][1]) if n in s else '0.0' for s in steps)}}};")
    # equalities the engine is built on: it uses the first name for both, so the values have to stay equal
    for a, b, k in (("CRESN", "CRESP", 1), ("CLOCN", "CLOCP", 1), ("RWB", "RWA", 1), ("RFW2", "RFW1", 1), ("RFW3", "RFW4", 2)):
        if abs(el[a][1] - k * el[b][1]) > 1e-9 * el[a][1]: sys.exit(f"gen_engine_values: {a} is no longer {k} times {b}: the engine takes that for granted, change it first")
    # what the pot laws give, checked against the deck at a spread of settings, so that a changed law can't pass unseen
    def close(a, b, w): assert abs(a - b) <= 1e-6 * max(abs(b), 1), (w, a, b)
    from scipy.interpolate import PchipInterpolator
    law = {q: PchipInterpolator(range(11), track(q)) for q in ("treble", "bass")}
    for x in (0.0, 1.0, 2.5, 5.0, 6.0, 7.1, 9.0, 10.0):
        e = elements(dict(gain=x, treble=x, bass=x, shade=x, sag=x, master=x, reverb=x)); lo = N.RMIN; fr = x / 10; tr = float(law["treble"](x)) / 100; ba = float(law["bass"](x)) / 100
        for p, tot in (("GAIN1", D.GAIN_POT), ("GAIN2", D.GAIN_POT), ("SHD", D.SHADE["pot"]), ("REV1", D.REV["Pot"]), ("MST1", D.MASTER_POT), ("MST2", D.MASTER_POT)):
            close(e[f"R{p}A"][1], max((1 - fr) * tot, lo), p); close(e[f"R{p}B"][1], max(fr * tot, lo), p)
        close(e["RTRBA"][1], max((1 - tr) * D.STACK["Pt"], lo), "TRB"); close(e["RTRBB"][1], max(tr * D.STACK["Pt"], lo), "TRB"); close(e["RBAS"][1], max(ba * D.STACK["Pb"], lo), "RBAS")
        close(e["RREV2"][1], max(fr * D.REV["Pot"], lo), "RREV2")
        close(e["RDPA"][1], max(fr * D.SAG["Pot"], 1), "RDPA"); close(e["RDPB"][1], max((1 - fr) * D.SAG["Pot"], 1), "RDPB")
    o += ["", "// the model cards"]
    j = j201(); o.append("struct J201Card { static constexpr double " + ", ".join(f"{k} = {f(j[k])}" for k in ("beta", "vto", "lambda", "vst", "z", "xi", "vbi")) + "; };   // the channel")
    o.append("struct Jfet { double rd, rs, cgs, cgd, is, n, isr, nr, vj, m; };")
    o.append("inline constexpr Jfet J201{" + ", ".join([f(j[k]) for k in ("rd", "rs", "cgs", "cgd")] + [f(j["gate"][k]) for k in ("is", "n", "isr", "nr", "vj", "m")]) + "};")
    o.append("struct Diode { double is, n, rs, cjo, vj, m, tt; };")
    for d in ("TLHR5400", "D1N4148", "BAV199", "D1N4007"): p = model(d); o.append(f"inline constexpr Diode {d}{{" + ", ".join(f(p[k]) for k in ("is", "n", "rs", "cjo", "vj", "m", "tt")) + "};")
    o.append("struct OpAmp { double gbw, sr, a0, dhi, dlo, ro, iq; };")
    for a in ("OPA2134", "OPA1655", "OPA4140", "LM3886"): p = opamp(a); o.append(f"inline constexpr OpAmp {a}{{" + ", ".join(f(p[k]) for k in ("gbw", "sr", "a0", "dhi", "dlo", "ro", "iq")) + "};")
    p = opamp("LM3886"); o.append("inline constexpr double kPaSpan[7] = {" + ", ".join(f(p[f"qt{k}"]) for k in range(1, 8)) + "}, kPaIq[7] = {" + ", ".join(f(p[f"qf{k}"]) for k in range(1, 8)) + "};")
    o += [f"inline constexpr double kMainsPeak = {f(D.XFMR['vac'] * 2 ** 0.5)}, kMainsHz = {f(D.XFMR['f'])}, kBridgeArea = 4.0;",
          f"inline constexpr double kTankRatedCurrent = {f(D.TANK['i_rated'])}, kTankRatedOutput = {f(D.TANK['v_rated'])};", ] + tank_lines(f) + ["}  // namespace rickhouse::values", ""]
    assert el["DB1"][0][-1] == "area=4"
    s = "\n".join(o)
    if check:
        def same(a, b):
            if a == b: return True
            la, lb = a.splitlines(), b.splitlines()
            if len(la) != len(lb): return False
            tok = re.compile(r"[-+]?(?:\d+\.\d*|\.\d+)(?:[eE][-+]?\d+)?|[-+]?\d+[eE][-+]?\d+")
            for x, y in zip(la, lb):
                if x == y: continue
                if tok.sub("#", x) != tok.sub("#", y): return False
                for u, v in zip(tok.findall(x), tok.findall(y)):
                    fu, fv = float(u), float(v)
                    if abs(fu - fv) > 1e-12 * max(abs(fu), abs(fv), 1e-30): return False
            return True
        if not os.path.exists(OUT) or not same(open(OUT).read(), s):
            import difflib
            old = open(OUT).read().splitlines() if os.path.exists(OUT) else []
            for l in list(difflib.unified_diff(old, s.splitlines(), fromfile=OUT, tofile="generated", lineterm=""))[:40]:
                print(l)
            sys.exit("gen_engine_values: source/dsp/RickhouseValues.h differs from the circuit: run tools/gen_engine_values.py")
        print(f"RickhouseValues.h matches the circuit (netlist {N.src_hash()}, topology {topo})"); return
    open(OUT, "w").write(s); print(f"wrote {OUT} (netlist {N.src_hash()}, topology {topo})")
if __name__ == "__main__": main("--check" in sys.argv[1:])
