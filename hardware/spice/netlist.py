"""Rickhouse ngspice netlist, built from design.py (SPDX-License-Identifier: AGPL-3.0-or-later).

build(knobs, source=..., supply=...) returns the netlist text without analysis lines; the callers (hardware/verify/*.py,
tools/render.py) add .op / .ac / .noise / .tran. Every knob is a parameter: knobs = {"gain": 0..10, ...}.

source:  "pickup"  the Telecaster bridge pickup model, its EMF from VEMF (AC 1 for .ac / .noise, a file for .tran)
         "jack"    a voltage source straight at the input jack (VJACK), for stage tests
supply:  "dc"      the reservoirs as DC sources at their no-load voltage (for .op / .ac / .noise: a sine source reads 0 there)
         "xfmr"    the transformer, bridge and reservoirs (transients); the sources start at their crest so .op charges the rails
"""
import math, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import design as D
import ngrun

HERE = os.path.dirname(os.path.abspath(__file__))
MODELS = os.path.join(HERE, "models.lib")
RMIN = 1.0   # a pot's end resistance (ohms): the wiper never shorts an end

def pot(name, a, w, b, total, frac):
    """a pot from a to b (its wiper w at frac of the travel from b)"""
    rb = max(frac * total, RMIN); ra = max((1 - frac) * total, RMIN)
    return f"R{name}A {a} {w} {ra:.9g}\nR{name}B {w} {b} {rb:.9g}\n"

def noisy_rails():
    """each regulator: its set voltage, then a labeled noise source in series (the thermal noise of a 1k resistor scaled to the sheet's density)"""
    e1k = math.sqrt(4 * 1.380649e-23 * 300.15 * 1e3); o = []
    for n, node, v in (("P", "vp15", D.VOP), ("N", "vn15", -D.VOP), ("J", "vjf", D.VJ)):
        src = {"P": "VP15", "N": "VN15", "J": "VJ"}[n]
        o.append(f"{src} {node}q 0 {v}\nRNZ{n} nz{n.lower()} 0 1k\nENZ{n} {node} {node}q nz{n.lower()} 0 {D.REG_NOISE[n] / e1k:.6g}")
    return "\n".join(o) + f"\nRJF vjf vj {D.VJ_RC[0]:g}\nCJF vj 0 {D.VJ_RC[1]:g}"

def tail(n, key, rt):
    """a J201 pair's tail to -15 V, split with a capacitor to ground (design.TAIL)"""
    q = D.TAIL.get(key)
    return f"RT{n}A s{n} t{n}m {q[0]:g}\nRT{n}B t{n}m vn15 {q[1]:g}\nCT{n} t{n}m 0 {q[2]:g}" if q else f"RT{n} s{n} vn15 {rt:g}"

def dual(name, a, w, total, frac, loads):
    """a dual-gang pot as a passive cascade: gang 1 from a to ground, gang 2's top on gang 1's wiper, each wiper loaded to ground"""
    m = f"{w}m"
    return (pot(name + "1", a, m, "0", total, frac) + f"R{name}L1 {m} 0 {loads[0]:g}\n"
            + pot(name + "2", m, w, "0", total, frac) + f"R{name}L2 {w} 0 {loads[1]:g}\n")

def mfb_bp(f0, Q, H0, C):
    """multiple-feedback band-pass (inverting): R1 in, R2 to ground, R3 feedback, both capacitors C"""
    w = 2 * math.pi * f0
    return Q / (H0 * w * C), Q / ((2 * Q * Q - H0) * w * C), 2 * Q / (w * C)

E96 = [100, 102, 105, 107, 110, 113, 115, 118, 121, 124, 127, 130, 133, 137, 140, 143, 147, 150, 154, 158, 162, 165, 169, 174,
       178, 182, 187, 191, 196, 200, 205, 210, 215, 221, 226, 232, 237, 243, 249, 255, 261, 267, 274, 280, 287, 294, 301, 309, 316,
       324, 332, 340, 348, 357, 365, 374, 383, 392, 402, 412, 422, 432, 442, 453, 464, 475, 487, 499, 511, 523, 536, 549, 562, 576,
       590, 604, 619, 634, 649, 665, 681, 698, 715, 732, 750, 768, 787, 806, 825, 845, 866, 887, 909, 931, 953, 976]
def e96(r):
    """the nearest E96 value (computed resistors are built from the series, so the netlist uses the part you'd buy)"""
    d = 10 ** math.floor(math.log10(r)); m = r / d * 100
    return min(E96 + [1000], key=lambda v: abs(math.log(v / m))) * d / 100

def opa(nm, inp, inn, out, part="OPA2134", vcc="vp15", vee="vn15"):
    return f"X{nm} {inp} {inn} {out} {vcc} {vee} {part}\n"

def clip_strings(l):
    """the L branch's feedback strings between the summing node cln and the output cla:
    the knee: n_dn red LEDs (+ n_si 1N4148) through Rled, conducting when the output swings negative, and (n_up, n_up_si) the
    same through its own Rled when it swings positive (none: a one-sided knee);
    the ceiling: n_cu red LEDs (+ n_cu_si 1N4148) conducting on the output's positive swing, n_cd (+ n_cd_si) on its negative,
    straight across (hard limits near the J pair's own saturation level)"""
    t = []
    kinds = ["TLHR5400"] * l["n_dn"] + ["D1N4148"] * l.get("n_si", 0)
    if kinds:
        t.append(f"RLS cln lsn {l['Rled']:g}")
        dn = ["lsn"] + [f"ld{k}" for k in range(1, len(kinds))] + ["cla"]
        t += [f"DLD{k} {dn[k]} {dn[k + 1]} {m}" for k, m in enumerate(kinds)]
    # (2026-12-10) the knee's output-positive twin (n_up red LEDs + n_up_si 1N4148 through Rled), for a two-sided knee
    ku = ["TLHR5400"] * l.get("n_up", 0) + ["D1N4148"] * l.get("n_up_si", 0)
    if ku:
        t.append(f"RLU cln lun {l['Rled']:g}")
        un = ["cla"] + [f"lu{k}" for k in range(1, len(ku))] + ["lun"]
        t += [f"DLU{k} {un[k]} {un[k + 1]} {m}" for k, m in enumerate(ku)]
    nu, nd = l.get("n_cu", l.get("n_ceil", 0)), l.get("n_cd", l.get("n_ceil", 0))   # ceiling LEDs: output-positive / -negative side
    cu = ["TLHR5400"] * nu + ["D1N4148"] * l.get("n_cu_si", 0); cd = ["TLHR5400"] * nd + ["D1N4148"] * l.get("n_cd_si", 0)
    if cu:
        up = ["cln"] + [f"lcu{k}" for k in range(1, len(cu))] + ["cla"]; t += [f"DLCU{k} {up[k + 1]} {up[k]} {m}" for k, m in enumerate(cu)]
    if cd:
        dw = ["cln"] + [f"lcd{k}" for k in range(1, len(cd))] + ["cla"]; t += [f"DLCD{k} {dw[k]} {dw[k + 1]} {m}" for k, m in enumerate(cd)]
    return "\n".join(t)

def string(tag, frm, to, kinds):
    """diodes in series from `frm` to `to`, which conduct when `frm` is the higher"""
    n = [frm] + [f"{tag.lower()}{k}" for k in range(1, len(kinds))] + [to]; return [f"D{tag}{k} {n[k]} {n[k + 1]} {m}" for k, m in enumerate(kinds)]

def share_stage(nm, inp, out, step=0):
    """Clip after the pair's divider: the drive stage (deck C), the share stage with the feedback strings (deck B), the first ceiling behind Rc, deck D straight on it, the makeup, the second
    ceiling behind Rc2 and its follower into `out`. Every clean signal sees unity but for the trim (design.CLIPS, clip_decks()). A deck at its common end is a contact (RMIN)."""
    cs = D.CLIPS; k = D.clip_decks()[step]; r = lambda x: f"{max(x, RMIN):.6g}"; n = lambda x: nm + x; t = []
    t.append(f"R{nm}AG {n('an')} {n('agc')} {cs['Rg']:g}\nC{nm}AGC {n('agc')} 0 {cs['Cgl']:g}\nR{nm}AF {n('ai')} {n('an')} {r(k['C'])}"); t.append(opa(nm + "A", inp, n("an"), n("ax"))); t.append(f"R{nm}BO {n('ax')} {n('ai')} {cs['Rbo']:g}")   # the switch's wires and the share stage's network not straight on the output
    t.append(f"C{nm}AC {n('ax')} {n('an')} {cs['Cfa']:g}")   # the drive stage's lead capacitor: wiring on its inverting input
    t.append(f"R{nm}G {n('n')} {n('gc')} {e96(cs['R0s']):.6g}\nC{nm}GC {n('gc')} 0 {cs['Cgl']:g}\nR{nm}X {n('n')} {n('o')} {r(k['B'])}")
    t.append(f"C{nm}FX {n('n')} {n('o')} {cs['Cfix']:g}")
    if k["E"]: t.append(f"C{nm}F {n('n')} {n('o')} {k['E']:g}")
    t.append(clip_strings(D.CLIPL).replace("cln", nm + "n").replace("cla", nm + "o").replace("lsn", nm + "ls").replace(" ld", " " + nm + "ld").replace(" lc", " " + nm + "lc").replace(" lu", " " + nm + "lu")
             .replace("RLS ", f"R{nm}LS ").replace("DLD", f"D{nm}LD").replace("DLC", f"D{nm}LC").replace("RLU ", f"R{nm}LU ").replace("DLU", f"D{nm}LU"))
    t.append(f"R{nm}L {n('ai')} {n('lg')} {cs['Rlag']:g}\nC{nm}L {n('lg')} {n('n')} {cs['Clag']:g}")   # less loop gain above 1 MHz, where the switch's wires on the - input turn the phase
    t.append(opa(nm + "S", n("ai"), n("n"), n("o")))
    t.append(f"R{nm}C {n('o')} {n('c')} {cs['Rc']:g}"); up, dn = cs["ceil1"]; t += string(nm + "CU", n("c"), "0", up) + string(nm + "CD", "0", n("c"), dn)
    t.append(f"R{nm}DT {n('c')} {n('dv')} {r(k['D'])}\nR{nm}DB {n('dv')} {n('dbc')} {cs['Rd']:g}\nC{nm}DBC {n('dbc')} 0 {cs['Cdv']:g}")
    t.append(f"R{nm}MG {n('mn')} 0 {cs['Rg']:g}\nR{nm}MF {n('mo')} {n('mn')} {cs['Rmf']:g}"); t.append(opa(nm + "M", n("dv"), n("mn"), n("mo")))
    t.append(f"R{nm}C2 {n('mo')} {n('c2')} {cs['Rc2']:g}"); up, dn = cs["ceil2"]; t += string(nm + "EU", n("c2"), "0", up) + string(nm + "ED", "0", n("c2"), dn)
    t.append(opa(nm + "B", n("c2"), out, out)); return "\n".join(t) + "\n"

def pa_iq(card=None):
    """(2026-12-17) the LM3886 card's quiescent current (A), read from spice/models.lib (design.PA_CARD's card, or the one named)"""
    import re
    t = open(MODELS).read(); c = card or D.PA_CARD
    m = re.search(rf"^\.subckt {re.escape(c)} inp inn out vcc vee\n(.*?)^\.ends", t, re.S | re.M); assert m, c
    v = re.search(r"\biq=([0-9.eE+-]+)([a-zA-Z]*)", m.group(1)).group(1, 2)
    return float(v[0]) * {"": 1.0, "m": 1e-3, "u": 1e-6}[v[1].lower()]
def pa_qline(card=None):
    """(2026-12-17) the LM3886 card's quiescent table q(span) as a B-source line (for power_cycle.py's LM3886P, so the two agree)"""
    import re
    t = open(MODELS).read(); c = card or D.PA_CARD
    m = re.search(rf"^\.subckt {re.escape(c)} inp inn out vcc vee\n(.*?)^\.ends", t, re.S | re.M); assert m, c
    v = dict(re.findall(r"\b(q[tf]\d)=([-+0-9.eE]+)", m.group(1)))
    pts = ", ".join(f"{v[f'qt{k}']},{v[f'qf{k}']}" for k in range(1, 8))
    return f"Bq q 0 V=pwl(min(max(V(vcc)-V(vee),{v['qt1']}),{v['qt7']}), {pts})"
_RD = {}
class Deck(str):
    """a built deck, or a piece of one: a text replace that finds nothing stops the run (2026-12-25); what is made from it by adding or trimming stays one. `swap` is the same for one kind of line, by a pattern"""
    def replace(self, a, b, n=-1):
        if a not in self: raise ValueError(f"an edit finds nothing to change in the deck: {a[:120]!r}")
        return Deck(str.replace(self, a, b, n))
    def __add__(self, o): return Deck(str.__add__(self, o))
    def __radd__(self, o): return Deck(o + str(self))
    def strip(self, *c): return Deck(str.strip(self, *c))
    def rstrip(self, *c): return Deck(str.rstrip(self, *c))
    def lstrip(self, *c): return Deck(str.lstrip(self, *c))
def swap(t, rx, to, n=1):
    """t (a text, or a list of lines) with the pattern rx (^ and $ at each line) replaced; it has to be found n times (n=None: at least once), or the run stops"""
    import re
    if isinstance(t, list): u = [re.subn(rx, to, l, flags=re.M) for l in t]; k = sum(c for _, c in u); o = [x for x, _ in u]
    else: o, k = re.subn(rx, to, t, flags=re.M); o = Deck(o)
    if k != n if n is not None else not k: raise ValueError(f"an edit finds {k} places in the deck, not {'one or more' if n is None else n}: {rx[:120]!r}")
    return o

def src_hash():
    """a short hash of the circuit ngspice is given (deckhash.py): the builders' decks, the cards and the values. Results are kept by it"""
    import deckhash
    return deckhash.kept()[:12]
def reg_deck():
    """the ideal-rail netlist at the defaults with the speaker's protection and the mute by rail level on its rails: what the regulators feed"""
    import mute_block as MB
    t = build(dict(D.DEFAULTS), supply="dc").replace("VISPK po spa 0", "VISPK pox spa 0\n" + D.part_netlist(D.DC_PROTECT, "po", "pox"))
    return Deck(t.rstrip("\n") + "\nRGPX gp 0 1m\nRMCX mc 0 1meg\n" + MB.netlist(MB.SET) + "\n")
def reg_draw(iq=None):
    """the regulators' input currents (A), which the reservoirs give: j = the +22 V JFET rail, p = +15 V, n = -15 V, from the ideal-rail netlist's operating point at the defaults with the speaker's protection and the
    mute by rail level on the same rails (2026-12-25: they were left out, 11.2 and 8.5 mA; ngspice .op: the currents of VJ, VP15 and VN15). iq="max": every op-amp at its sheet's highest supply current.
    Cached in work/cache/ on the hash of that deck, so it follows every change to the circuit."""
    import json, re, subprocess, tempfile, deckhash
    t = reg_deck()
    extra = sum(D.IQ_MAX[p] - D.IQ_TYP[p] for p in re.findall(r"(?m)^X\S+ \S+ \S+ \S+ vp15 vn15 (\S+)", t)) if iq == "max" else 0.0
    key = deckhash.of(t) + ("_iqmax" if iq else "")
    if key in _RD: return _RD[key]
    cd = os.path.join(os.path.dirname(os.path.dirname(HERE)), "work", "cache"); os.makedirs(cd, exist_ok=True); cf = os.path.join(cd, f"reg_draw_{key}.json")
    if os.path.exists(cf):
        _RD[key] = json.load(open(cf)); return _RD[key]
    t += "\n.control\nop\nprint i(VJ) i(VP15) i(VN15)\n.endc\n.end\n"
    with tempfile.TemporaryDirectory() as d:
        p = os.path.join(d, "rd.cir"); open(p, "w").write(t)
        r = subprocess.run(["nice", "-n", str(max(0, 10 - os.nice(0))), "ngspice", "-b", p], capture_output=True, text=True, timeout=300)
    o = r.stdout + r.stderr
    g = lambda k: float(re.search(rf"^\s*{re.escape(k)}\s*=\s*([-+0-9.eE]+)", o, re.M | re.I).group(1))
    rd = dict(j=-g("i(vj)"), p=-g("i(vp15)") + D.REG_ADJ["iadj_p"] + extra, n=g("i(vn15)") + D.REG_ADJ["iadj_n"] + extra)   # + each regulator's ADJ current
    assert r.returncode == 0 and all(v > 0 for v in rd.values()), (r.returncode, rd, o[-500:])
    json.dump(rd, open(cf, "w")); _RD[key] = rd; return rd
JFET = os.environ.get("RH_JFET", "J201MX")   # (2026-12-24) RH_JFET=vendor: the vendor's level 1 card, for the comparison of the two only
def spread(s, jfets):
    """the J201 positions named in jfets on their own copies of the vendor card, with that part's beta and intercept (RH_JFET=vendor)"""
    import re
    card = re.search(r"^\.model J201 NJF\(.*\n(?:\+.*\n)*", open(MODELS).read(), re.M).group(0)
    for q, p in jfets.items():
        s, n = re.subn(rf"^(J{q}[AB]? .*) J201$", rf"\1 J201{q}", s, flags=re.M); assert n in (1, 2), q
        m = card.replace("J201 NJF", f"J201{q} NJF").replace("Beta=1.304m", f"Beta={p.get('beta', 1.304):g}m").replace("Vto=-.5961", f"Vto={p.get('vp', -0.5961):g}")
        s += m
    return s
def jfet(q):
    """the transistor inside position q ("Q1", "Q3A"), as ngspice names it: @...[id], onoise_..._1overf"""
    return f"j.xj{q.lower()}.j1" if JFET == "J201MX" else f"j{q.lower()}"
def cards(s, jfets=None, heat=None, temp=None):
    """every J201 as the subcircuit J201MX. A position with its own part (jfets) or temperature gets its own copy, J201MX_Qn: Beta and Vto at 27 C are the part's; at T the vendor card's
    coefficients apply (Beta 1.01^(-0.5 dT), Vto -2.5 mV/K), and Vst goes with the absolute temperature. The gate diodes follow .temp by themselves, or their own temp= where one position is heated"""
    import re
    sub = re.search(r"^\.subckt J201MX d g s\n.*?^\.ends J201MX\n", open(MODELS).read(), re.M | re.S).group(0); own = {}
    def one(m):
        q, nodes = m.group(1), m.group(2); p = next((p for k, p in (jfets or {}).items() if q in (k, k + "A", k + "B")), None); h = next((t for k, t in (heat or {}).items() if re.match(rf"(?:{HEAT[k]})$", "J" + q)), None)
        t = h if h is not None else temp
        if p is None and t is None: return f"XJ{q} {nodes} J201MX"
        t = 27.0 if t is None else t; p = p or {}; c = sub.replace("J201MX", f"J201MX_{q}").replace("Beta=1.304m", f"Beta={p.get('beta', 1.304) * 1.01 ** (-0.5 * (t - 27)):.6g}m")
        c = c.replace("Vto=-0.5961", f"Vto={p.get('vp', -0.5961) - 2.5e-3 * (t - 27):.6g}").replace("Vst=0.051704", f"Vst={0.051704 * (t + 273.15) / 300.15:.6g}")
        if h is not None: c = re.sub(r"^(Dg[sd] .*)$", rf"\1 temp={h:g}", c, flags=re.M)
        own[q] = c; return f"XJ{q} {nodes} J201MX_{q}"
    s = re.sub(r"^J(Q\d[AB]?) (\w+ \w+ \w+) J201$", one, s, flags=re.M); assert not re.search(r"^J", s, re.M)
    for k in jfets or {}: assert k in own or k + "A" in own, k
    return s + "".join(own.values())
# (2026-12-23) positions that can be heated on their own (build's heat=), each with the semiconductors that set its working point
HEAT = {"Q1": r"JQ1", "Q2": r"JQ2|DQ2K", "Clip pair": r"JQ3[AB]", "Clip diodes": r"DS1\w+", "Shade": r"JQ5|DFW\d|DENV|DVCC", "driver": r"JQ4[AB]"}
def offsets(s, sign, chip=True):
    """(2026-12-23) the offset corner: what is coupled to the speaker at DC, at the sheets' maxima, all pushing one way (sign +1 or -1). design.OFFSET: the LM3886's and the
    infrasonic stage's input offsets as one source ahead of RPAI, and the LM3886's bias currents (the sheet's maximum, apart by its maximum offset current) through the real
    resistors. chip=False: without the LM3886's own offset voltage (spice/power.py then puts it behind the mute)."""
    o = D.OFFSET; a = "RPAI pho pinp "; assert s.count(a) == 1
    return s.replace(a, f"VOSPA phv pho {sign * (o['ph'] + (o['pa'] if chip else 0)):g}\nRPAI phv pinp ").rstrip("\n") + \
        f"\nIBPA 0 pinp {sign * o['ib']:g}\nIBNA 0 pn {sign * (o['ib'] - o['ios']):g}\n* corner offset={'+' if sign > 0 else '-'}max\n"
def heated(s, heat):
    """the named positions at their own temperature (C), the rest of the deck at .temp"""
    import re
    for q, tc in heat.items():
        s, n = re.subn(rf"^((?:{HEAT[q]}) .*)$", rf"\1 temp={tc:g}", s, flags=re.M); assert n or (JFET == "J201MX" and re.search(rf"^X(?:{HEAT[q]}) ", s, re.M)), q
    return s
def build(knobs=None, source="pickup", supply="dc", emf_file=None, tank_file=None, title="Rickhouse", rails="ideal", ground="star", rails_ic=False,
          jfets=None, temp=None, heat=None, offset=None, iq=None):
    """rails "real" (supply "xfmr" only; verify/supply_hum.py): the +22 V JFET rail as built (the JTAP doubler, a behavioral
    LT3014B with its data-sheet ripple rejection and noise, the 100 ohm / 1000 uF filter) in place of the ideal VJ, and a power
    ground node gp (the transformer's center tap, the reservoirs, C_LOC, the taps, the regulators' returns) joined to the signal
    ground 0 by a star wire (10 mOhm + 100 nH). ground "ct_on_signal" (the layout mistake, for the README's note): the center tap
    on the signal ground instead, so every charging pulse crosses the star wire. rails_ic=True: an .ic at the doubler's level
    (off by default: beside a signal file it stalled ngspice's timestep at t = 0; from cold the doubler levels off in ~1.5 s)."""
    # iq="max": the regulators' draw with every op-amp at its sheet's highest supply current (reg_draw).
    # (2026-12-23) jfets: part spread, {"Q2": dict(beta=0.92, vp=-1.15, trim=0.13), "Q4": ...}: that position's J201 (both halves of a pair) gets the
    # fitted beta (mA/V^2) and intercept (V); trim: Q2's trimmer as set for that part. temp: the circuit's temperature (C). heat, {"Q2": 50}: that position alone at its own temperature (HEAT).
    P = D.pots(knobs or {}); kn = D.knobs(knobs)
    t = [f"* {title}: " + " ".join(f"{k}={v:g}" for k, v in kn.items()), f".include {MODELS}"]
    a = t.append

    # ------------------------------------------------ supplies
    real = rails == "real" and supply == "xfmr"; G = "gp" if real else "0"; CT = ("0" if ground == "ct_on_signal" else "gp") if real else "0"
    if rails == "noisy":   # (2026-12-23) the three regulators with their sheets' output noise (design.REG_NOISE), and the +22 V rail's filter
        t.append(noisy_rails())
    else:
        a((f"VJ vj 0 {D.VJ}\n" if not real else "") + f"VP15 vp15 0 {D.VOP}\nVN15 vn15 0 {-D.VOP}")
    ra = D.REG_ADJ   # (2026-12-17) the LM317 / LM337 program dividers (R1 OUT-ADJ, R2 ADJ-ground): their current is the regulators' own load
    a(f"RADJP1 vp15 adjp {ra['r1']:g}\nRADJP2 adjp {G} {ra['r2p']:g}\nRADJN1 vn15 adjn {ra['r1']:g}\nRADJN2 adjn {G} {ra['r2n']:g}")
    r1, r2 = D.VREF_DIV
    a(f"RREF1 vj vref {r1:g}\nRREF2 vref 0 {r2:g}\nCREF vref 0 10u")
    vpk = D.XFMR["vac"] * math.sqrt(2)
    if supply == "xfmr":
        f = D.XFMR["f"]
        # center-tapped secondary, CT grounded; each half a cosine (crest at t = 0), its winding resistance
        a(f"VTA xa0 {CT} SIN(0 {vpk:.6g} {f} 0 0 90)\nVTB xb0 {CT} SIN(0 {vpk:.6g} {f} 0 0 270)")
        a(f"RWA xa0 xa {D.XFMR['rw']}\nRWB xb0 xb {D.XFMR['rw']}")
        a("DB1 xa vpr D1N4007 area=4\nDB2 xb vpr D1N4007 area=4\nDB3 vnr xa D1N4007 area=4\nDB4 vnr xb D1N4007 area=4")
    else:
        vdc = vpk - 0.75
        a(f"VPR vpr0 0 {vdc:.6g}\nRPR vpr0 vpr {D.XFMR['rw']}\nVNR vnr0 0 {-vdc:.6g}\nRNR vnr0 vnr {D.XFMR['rw']}")
    a(f"CRESP vpr {G} {D.C_RES:g}\nCRESN vnr {G} {D.C_RES:g}")
    if supply == "xfmr":   # (2026-12-09) the regulators (LM317: +22 V JFET rail and +15 V; LM337: -15 V) draw from the reservoirs, ahead of Sag
        # (constant: the op-amps' quiescent current dominates; a current-controlled mirror of the ideal sources stalled ngspice's
        # timestep at the hot corner; verify/regulators.py checks the constants against what the rails deliver)
        rd = reg_draw(iq); jt = getattr(D, "JTAP", None)
        if jt:   # the +22 V LDO on its own tap (design.JTAP); the +-15 V regulators on the reservoirs
            a(f"CJTP xa vjm {jt['Cp']:g}\nDJTA {G} vjm {jt['D']}\nDJTB vjm vjt {jt['D']}\nRJTAP vjt vjr {jt['R']:g}\nCJTAP vjr {G} {jt['C']:g}\nIREGJ vjr {G} {rd['j']:g}")
            a(f"IREGP vpr {G} {rd['p']:g}\nIREGN {G} vnr {rd['n']:g}")
            if real:   # the LT3014B (behavioral, output referred to its ground pin on gp): 70 dB ripple rejection to ~1 kHz, falling to 40 dB
                # toward 30 kHz (a first-order high-pass path), 0.35 V dropout, 0.05 ohm out (its 150 uV noise: supply_hum.py, by the rail's AC
                # transfer: a TRNOISE source here stalled ngspice's timestep); set
                # 0.11 V high for the filter's drop at 1.1 mA; then 100 ohm / 1000 uF to the JFET loads, the cap on the signal ground
                rr, cc = D.VJ_RC; vset = D.VJ + rr * rd["j"]
                a(f"ELIN lin 0 vjr {G} 1\nCLH1 lin lh1 1u\nRLH1 lh1 0 159k\nCLH2 lin lh2 5.3n\nRLH2 lh2 0 1k")
                # linear (two VCVS on a fixed set point): no dropout branch, which stalled ngspice's timestep beside the signal file;
                # dropout is regulators.py's question (the tap clears 22.7 V from the first 50 ms on)
                a(f"VLDS ldo0 {G} DC {vset:.6g}\nELD1 ldo1 ldo0 lh1 0 3.16e-4\nELD2 ldo ldo1 lh2 0 1e-2")
                a(f"RLDO ldo vjf 0.05\nCLDO vjf 0 {D.LDO_CAPS['Cout']:g}\nRJF vjf vj {rr:g}\nCJF vj 0 {cc:g}")
                if rails_ic: a(f".ic v(vjr)={2 * vpk - 1.6:.4g}")   # the doubler's settled level (it charges over seconds from a cold start otherwise)
        else:
            a(f"IREGP vpr 0 {rd['j'] + rd['p']:g}\nIREGN 0 vnr {rd['n']:g}")
    rs = 1e-3   # the wire from the reservoir to C_LOC
    a(f"RSAGP vpr vps {rs:.6g}\nRSAGN vns vnr {rs:.6g}\nCLOCP vps {G} {D.C_LOC:g}\nCLOCN vns {G} {D.C_LOC:g}")
    if real: a("RGW gp gpw 10m\nLGW gpw 0 100n")

    # ------------------------------------------------ source: guitar + cable, or a voltage at the jack
    if source == "pickup":
        p, g = D.PICKUP, D.GUITAR
        if emf_file is None:
            emf = "VEMF emf 0 DC 0 AC 1"
        else:
            emf = (f"AEMF %v([emf]) emfsrc\n.model emfsrc filesource (file=\"{emf_file}\" amploffset=[0] amplscale=[1] "
                   f"timeoffset=0 timescale=1 timerelative=false amplstep=false)")
        a(emf)
        a(f"LPU emf pu1 {p['L']:g}\nRPU pu1 jk {p['Rdc']:g}\nRPE emf pu1 {p['Reddy']:g}\nCPU jk 0 {p['Cp']:g}")
        a(f"RGV jk 0 {g['vol']:g}\nRGT jk gtc {g['tone']:g}\nCGT gtc 0 {g['tone_c']:g}\nCCBL jk 0 {D.CABLE_C:g}")
    else:
        a("VJACK jk 0 DC 0 AC 1" if emf_file is None else
          f"AJK %v([jk]) jksrc\n.model jksrc filesource (file=\"{emf_file}\" amploffset=[0] amplscale=[1] timeoffset=0 "
          f"timescale=1 timerelative=false amplstep=false)")

    # ------------------------------------------------ input and Q1
    if D.FOLLOWER:   # (2026-12-14) the input follower and its guarded clamp (design.IN)
        i = D.IN
        a(f"RJK jk 0 {i['Rjack']:g}\nCJK jk 0 {i['Cin']:g}\nCC1 {'jc' if D.IN_RSER else 'jk'} bin {i['Cc']:g}\n{f"RJS jk jc {D.IN_RSER:g}" + chr(10) if D.IN_RSER else ""}RB1 bin vref {i['Rbias']:g}\nRPI bin bpi {i['Rpi']:g}")
        a("DPI1 bpi vp15 ESDI\nDPI2 vn15 bpi ESDI\nDG1 grd bin BAV199\nDG2 bin grd BAV199\n"
          f"RGD gin grd {i['Rgd']:g}\nDGR1 grd vp15 BAV99\nDGR2 vn15 grd BAV99" + ("\nDGZ1 grd gz D1N4148\nDGZ2 0 gz BZX84C10" if D.IN_GUARDZ else ""))
        a(opa("BI", "bpi", "gin", "gin", part="OPA1655") + (f"CBPI bpi 0 {i['Cpi']:g}\n" if "Cpi" in i else "") + f"RIN gin g1 {i['Rgate']:g}")
    else:
        i = D.IN_OLD
        a(f"RJK jk 0 {i['Rjack']:g}\nCJK jk 0 {i['Cin']:g}\nRST jk g1a {i['Rstop']:g}\nCC1 g1a g1 {i['Cc']:g}\nRB1 g1 vref {i['Rbias']:g}")
    q = D.Q1
    a(f"JQ1 d1 g1 s1 J201\nRD1 vj d1 {q['Rd']:g}\nRS1A s1 s1b {q['Rs_a']:g}\nRS1B s1b 0 {q['Rs_b']:g}\nCS1B s1b 0 {q['Cs_b']:g}")
    a("CB1 d1 b1i 1u\nRB1I b1i 0 1Meg"); a(opa("B1", "b1i", "b1", "b1", part=D.B1_PART))

    # ------------------------------------------------ tone stack (Treble, Bass), follower, Gain
    s = D.STACK
    a(f"RSRC b1 st {s['Rsrc']:g}\nCTR st tt {s['Ct']:g}\nRSLP st sj1 {s['Rslope']:g}\nCBS sj1 tb {s['Cb']:g}\nCMD sj1 mt {s['Cm']:g}\nRMID mt 0 {s['Rmid']:g}")
    a(pot("TRB", "tt", "tw", "tb", s["Pt"], P["treble"]))
    a(f"RBAS tb mt {max(P['bass'] * s['Pb'], RMIN):.9g}")
    a(opa("B2", "tw", "b2", "b2"))
    gci = getattr(D, "GAIN_CIN", 0.0)   # (2026-12-14) a DC-blocking cap ahead of the Gain cascade (B2's offset stays off the pot)
    if gci: a(f"CGTOP b2 gtop {gci:g}")
    ga = getattr(D, "GAIN_AFTER", None)
    if ga: a(pot("GAIN1", "gtop" if gci else "b2", "vw", "0", D.GAIN_POT, P["gain"]) + f"RGAINL1 vw 0 {ga['Rl1']:g}")   # (2026-12-23) section 1; section 2 follows Q2
    else: a(dual("GAIN", "gtop" if gci else "b2", "vw", D.GAIN_POT, P["gain"], D.GAIN_LF))   # dual-gang cascade with wiper loads (2026-12-09)

    # ------------------------------------------------ Q2 and the stagger attenuator into the Clip stage's buffer
    q = dict(D.Q2); qd = getattr(D, "Q2_DRIVE", "old")
    if qd == "old":
        a(f"CC2 vw g2 {q['Cc']:g}\nRL2 g2 0 {q['Rleak']:g}")
    elif qd == "dcg":   # (2026-12-15, the design review's question) no follower, no coupling cap: the Gain wiper to the gate through Rg
        a(f"RG2 vw g2 {D.Q2_DCG['Rg']:g}")
    else:   # (2026-12-15) candidates: the follower drives the gate DC-coupled (design.py, Q2_DRIVE)
        assert qd in ("follower", "a1f", "a2f"), qd
        if qd == "a1f": q.update(D.Q2_A1F)
        if qd == "a2f": q.update(D.Q2_A2F)
        f = D.Q2_F
        a(f"CC2 vw g2f {q['Cc']:g}\nRL2 g2f {'0' if qd == 'follower' else 'vref'} {q['Rleak']:g}")
        a(opa("B2F", "g2f", "g2o", "g2o", part=f["part"]) + f"CG2F g2f 0 {D.LOOP['Cg2f']:g}\n" + f"RG2 g2o g2 {f['Rg']:g}")
    a(f"JQ2 d2 g2 s2 J201\nRD2 vj d2 {q['Rd']:g}\nRS2A s2 s2b {q['Rs_a']:g}")
    tr = getattr(D, "Q2_TRIM", None); tc = (tr or {}).get("tc")
    fo = (tr or {}).get("ref")   # (2026-12-27) the follower's bias: design.Q2_TRIM
    if fo:
        a(f"RS2F q2e s2b {tr['Rout']:g}\nCS2B s2b 0 {tc['Cs_b']:g}\nRS2B q2bb q2k {tc['Rs_b']:g}\nCQ2B q2bb 0 {tr['Cin']:g}\n" + opa("Q2C", "q2bb", "q2e", "q2e", part=tr["part"]) + (f"DQ2K 0 q2k {tc['D']}\n" if tc["D"] else "VQ2K 0 q2k 0.62\n") + f"RQ2K q2k vn15 {tc['Rpull']:g}\nCQ2K q2k 0 {tc['Cd']:g}")
        a(f"RQ2R vp15 q2rf {tr['Rref']:g}\nXQ2R q2rf 0 LM4040_10\n" + pot("TQ2", "0", "wtr", "q2rf", tr["pot"], (jfets or {}).get("Q2", {}).get("trim", tr["pos"])) + f"RTQ2F q2rf wtm {tr['Rfix']:g}\nRTQ2W wtr wtm {tr['Rw']:g}\nRTQ2V wtm q2bb {tr['Rin']:g}\nCTQ2 wtm 0 {tr['Cm']:g}")
    elif tc: a(f"RS2B s2b q2k {tc['Rs_b']:g}\nCS2B s2b 0 {tc['Cs_b']:g}\nDQ2K 0 q2k {tc['D']}\nRQ2K q2k vn15 {tc['Rpull']:g}\nCQ2K q2k 0 {tc['Cd']:g}")
    else: a(f"RS2B s2b 0 {q['Rs_b']:g}\nCS2B s2b 0 {q['Cs_b']:g}")
    if tr and not fo: a(pot("TQ2", "vn15", "wtr", "vp15", tr["pot"], (jfets or {}).get("Q2", {}).get("trim", tr["pos"])) + (f"RTQ2W wtr wtm {tr['R'] / 2:g}\nRTQ2V wtm s2b {tr['R'] / 2:g}\nCTQ2 wtm 0 {tr['Cm']:g}" if tr.get("Cm") else f"RTQ2W wtr s2b {tr['R']:g}"))
    st = D.STAG
    a(f"CST d2 sta {st['Cc']:g}\nRSTT sta cpi {st['Rt']:g}\nRSTB cpi 0 {st['Rb']:g}")
    if "Rf" in st: a(f"RB3F cp b3n {st['Rf']:g}\nRB3G b3n 0 {st['Rg']:g}"); a(opa("B3", "cpi", "b3n", "cp") + f"CB3F cp b3n {D.LOOP['Cfb']:g}")   # (2026-12-15) tapped input, makeup gain
    else: a(opa("B3", "cpi", "cp", "cp"))

    # ------------------------------------------------ Clip: the pad (switch deck A) into the J201 pair, the share stage (deck B; drive decks C, D) at the tap
    j = D.CLIPJ; cs = D.CLIPS; r0 = e96(D.clip_r0()); x = max(P["clip"], RMIN)
    cpd = cs.get("Cpad", 0.0)   # (2026-12-14) deck A's R0 leg through a cap: no DC current in the pad ladder, no DC step per Clip step
    gn = "cp"
    if ga: gn = "gao"; a(f"CGA cp gac {ga['Cc']:g}\n" + pot("GAIN2", "gac", "gaw", "0", D.GAIN_POT, P["gain"])); a(opa("BG", "gaw", "gan", "gaq", part=ga["part"]) + f"RBGO gaq gao {ga['Rout']:g}\nRBGF gao gan {ga['Rfb']:g}\nCBGF gaq gan {ga['Cfb']:g}")
    a(f"RPDX {gn} cpp {x:.9g}\n" + (f"RPD0 cpp pdc {r0:.6g}\nCPD0 pdc 0 {cpd:g}" if cpd else f"RPD0 cpp 0 {r0:.6g}"))
    rs = max(j.get("Rsd", 0.0), 1e-3)
    # (2026-12-25) the gate straight from the pad: behind a coupling capacitor (1 uF into 1M) anything over about 6 V at gao charged it through the gate and shut the pair for a second or more. DESIGN.md, "The Clip pair's gate"
    a(f"RGJ cpp gja {j['Rgate']:g}\nJQ3A d3a gja s3a J201\nJQ3B d3b 0 s3b J201\nRS3A s3a s3 {rs:g}\nRS3B s3b s3 {rs:g}\n" + tail("3", "clip", j['Rt']))
    a(f"RD3A vj d3a {j['Rd']:g}\nRD3B vj d3b {j['Rd']:g}\nCJO d3a jo1 {getattr(D, 'CJO_C', 1e-6):g}\nRJT jo1 jo2 {j['Rdiv_t']:g}\nRJB jo2 0 {j['Rdiv_b']:g}")
    a(share_stage("S1", "jo2", "cw", P["clip_step"]))
    # ------------------------------------------------ Shade: inverting summer with the band-pass through a JFET VCR
    h = D.SHADE
    R1, R2, R3 = mfb_bp(h["f0"], h["Q"], 1.0, 10e-9)
    a(f"RBP1 cw bpa {e96(R1):.6g}\nRBP2 bpa 0 {e96(R2):.6g}\nCBP1 bpa bpn 10n\nCBP2 bpa bp 10n\nRBP3 bpn bp {e96(R3):.6g}"); a(opa("BP", "0", "bpn", "bp"))
    sci = h.get("Cin", 0.0)   # (2026-12-14) a DC-blocking film cap ahead of the Shade pot (BP's offset stays off it)
    if sci: a(f"CBPT bp bpt {sci:g}")
    a(pot("SHD", "bpt" if sci else "bp", "shw", "0", D.SHADE.get("pot", 10e3), P["shade"]) + (f"RSHL {'bpt' if sci else 'bp'} shw {D.SHADE['load']:g}\n" if D.SHADE.get("load") else ""))   # Shade: how much of the band reaches the VCR (0 = none: fully off)
    qd5 = "vdj" if h.get("Rser") else "vd"
    if h.get("Rser"): a(f"RVS vd vdj {h['Rser']:g}")
    a(f"RVT shw vd {h['Rtop']:g}\nRVB vd 0 {h['Rbot']:g}\nJQ5 {qd5} vg sj J201\nRVG1 {qd5} vg {h['Rg']:g}\nRVG2 vc vg {h['Rg']:g}")
    a(f"RSH1 cw sj {h['R1']:g}\nRSHF sj so {h['Rf']:g}"); a(opa("SH", "0", "sj", "so") + f"CSHF sj so {D.LOOP['Cfb']:g}")
    # side chain from Q1's follower (fixed threshold): CR high-pass, precision full-wave rectifier (gain 10), peak detector, offset amp
    rhp = 1 / (2 * math.pi * h["rhp_f"] * 10e-9)   # (RHP alone; with the rectifier's inputs in parallel the corner is ~3.9 kHz: design.SHADE)
    a(f"CHP {h.get('key', 'b1')} hpx 10n\nRHP hpx 0 {e96(rhp):.6g}")
    rd5 = h.get("rect_d", "D1N4148")
    a(f"RFW1 hpx fwa 10k\nDFW1 fwo1 fwa {rd5}\nDFW2 fwh fwo1 {rd5}\nRFW2 fwa fwh 10k"); a(opa("FW1", "0", "fwa", "fwo1") + f"CFW1 fwa fwh {D.LOOP['Cfb']:g}")
    a(f"RFW3 hpx fwb 20k\nRFW4 fwh fwb 10k\nRFW5 fwb fwr {h.get('rect', 200e3):g}"); a(opa("FW2", "0", "fwb", "fwr"))
    # (FW2: -(x 200/20 + H 200/10) = 10 (2 max(x,0) - x) = 10|x|; 2026-12-06: set on the owner's calibrated DI so medium picks leave the gate off and hard picks close it)
    if h.get("clamp"): a("DFW3 fwr fwl TLHR5400\nDFW4 fwl fwb D1N4148")   # the envelope's ceiling, by parts
    a(f"DENV fwr env1 D1N4148\nRATT env1 env {h['Ratt']:g}\nCENV env 0 {h['Cenv']:g}\nRREL env 0 {h['Rrel']:g}"); a(opa("EB", "env", "envb", "envb"))
    # offset amp: vc0 = A s env - Voff' (A = 1 + rf / (rg + rth)); the reference a 15 V divider (220 ohm bottom)
    rg = 10e3; A = h["Amax"]; tq = h.get("trim")
    if tq:   # the rest trimmer, set from Q5's own Vp (2026-12-23)
        q5 = (jfets or {}).get("Q5", {}); vo = 2 * abs(q5.get("vp", -0.5961)) + tq["under"]; tot = tq["Rt"] + tq["P"] + tq["Rb"]; rf = (A - 1) * (rg + 1.25e3)
        def rest(p): lo = tq["Rb"] + p * tq["P"]; return e96(rf) / (rg + lo * (tot - lo) / tot) * D.VOP * lo / tot
        p = q5.get("trim", min(max(float(__import__("scipy.optimize", fromlist=["x"]).brentq(lambda p: rest(p) - vo, -0.5, 1.5)), 0.0), 1.0))
        a(f"RSO1 vp15 vrt {tq['Rt']:g}\nRSO2 vrb 0 {tq['Rb']:g}\n" + pot("TQ5", "vrt", "vrf", "vrb", tq["P"], p).rstrip())
    else:
        rb = 220.0; rf = (A - 1) * (rg + rb); vth = -h["Voff"] / (rf / (rg + rb)); rt = rb * (D.VOP - vth) / vth          # rth ~ rb (rb << the top resistor)
        a(f"RSO1 vp15 vrf {e96(rt):.6g}\nRSO2 vrf 0 {rb:g}")
    a(f"RSG vrf vcn {rg:g}\nRSF vcn vc0 {e96(rf):.6g}"); a(opa("VC", "envb", "vcn", "vc0") + f"CVCF vcn vc0 {D.LOOP['Cfb']:g}")
    a("RVCC vc0 vc 4.7k\nDVCC vc 0 D1N4148")

    # ------------------------------------------------ reverb: send (voltage drive into the input coil), recovery, the Reverb pot
    tk, rv = D.TANK, D.REV
    a(f"RDV1 so rdi {rv['Rdv1']:g}\nRDV2 rdi 0 {rv['Rdv2']:g}")
    if "Chp" in rv:   # (2026-12-15) the send's 150 Hz high-pass: a unity-gain Sallen-Key around RD
        a(f"CSD1 rdi rdh {rv['Chp']:g}\nCSD2 rdh rdp {rv['Chp']:g}\nRSD1 rdh {'rdn' if 'lift' in rv else 'rdo'} {rv['Rhp1']:g}\nRSD2 rdp 0 {rv['Rhp2']:g}")
        if "lift" in rv:   # (2026-12-25) the send lifts the highs, the recovery the lows by as much: the tank's coil has room above some 500 Hz, and the recovery's hiss does not rise there. RSD1 comes from the inverting input, which follows the + input, so the high-pass stays as it is
            l = rv["lift"]; a(f"RSDF rdo rdn {l['Rf']:g}\nRSDG rdn rdg {l['Rg']:g}\nCSDG rdg 0 {l['Cg']:g}"); a(opa("RD", "rdp", "rdn", "rdo"))
        else: a(opa("RD", "rdp", "rdo", "rdo"))
    else:
        a(opa("RD", "rdi", "rdo", "rdo"))
    a(f"RRDS rdo rc1 {rv['Rdrv']:g}\nVISND rc1 rc2 0\nLTKI rc2 rc3 {tk['Lin']:g}\nRTKI rc3 0 {tk['Rin']:g}")
    if tank_file is not None:
        a(f"ATK %v([tke]) tksrc\n.model tksrc filesource (file=\"{tank_file}\" amploffset=[0] amplscale=[1] timeoffset=0 "
          f"timescale=1 timerelative=false amplstep=false)")
    else:
        a("VTK tke 0 DC 0")
    a(f"LTKO tke tk1 {tk['Lout']:g}\nRTKO tk1 tko {tk['Rout']:g}\nRRLD tko 0 {rv['Rload']:g}")
    rl = "rrl" if "lift" in rv else "rro"; a(f"RRG rrn 0 {rv['Rg']:g}\nRRF rrn {rl} {rv['Rf']:g}\nCRF rrn {rl} {rv['Cf']:g}" + (f"\nRRL rrl rro {rv['lift']['Rl']:g}\nCRL rrl rro {rv['lift']['Cl']:g}" if "lift" in rv else "")); a(opa("RR", "tko", "rrn", "rro", part=rv.get("rr_part", "OPA2134")))
    if "Rs" in rv:   # (2026-12-25) one gang divides; the other, as a rheostat to ground behind Rs, takes the return down once more as the knob reaches 0, where a pot's end resistance alone leaves the wet 60 dB under Reverb 10
        a(f"CRV rro rvs 4.7u\nRREVS rvs rvt {rv['Rs']:g}\nRREV2 rvt 0 {max(P['reverb'] * rv['Pot'], RMIN):g}\n" + pot("REV1", "rvt", "rvw", "0", rv["Pot"], P["reverb"]).rstrip()); a(f"RREVP rvw 0 {rv['Rwp']:g}")   # RREVP: the pot's wiper open
    else: a(f"CRV rro rvt 4.7u"); a(dual("REV", "rvt", "rvw", rv["Pot"], P["reverb"], rv["Rlf"]))
    m = D.MIX
    mci = m.get("Cin", 0.0)   # (2026-12-14) film caps in series with the mixer's two inputs: the Clip chain's DC stays off MX and Master
    if mci: a(f"CMXD so mxdc {mci:g}\nRMXD mxdc mxn {m['Rd']:g}\nCMXR rvw mxrc {mci:g}\nRMXR mxrc mxn {m['Rr']:g}\nRMXF mxn mx {m['Rf']:g}")
    else: a(f"RMXD so mxn {m['Rd']:g}\nRMXR rvw mxn {m['Rr']:g}\nRMXF mxn mx {m['Rf']:g}")
    a(opa("MX", "0", "mxn", "mx") + f"CMXF mxn mx {D.LOOP['Cfb']:g}")
    mti = getattr(D, "MASTER_CIN", 0.0)   # (2026-12-14) a DC-blocking cap ahead of the Master cascade
    if mti: a(f"CMTOP mx mtop {mti:g}")
    mk = D.MIX.get("make")
    if mk:   # (2026-12-25) the mixer's 4.8 dB back, between the Master's two gangs: the second turns the stage's noise down with the rest. Lf1 stands for the old 2.2k and the second gang, which no longer loads the first
        a(f"RMTOP1 mtop mtp1 {mk['Rtop']:g}\nRMTOP2 mst2 mtp2 {mk['Rtop']:g}"); a(pot("MST1", "mtp1", "mstm", "0", D.MASTER_POT, P["master"]) + f"RMSTL1 mstm 0 {mk['Lf1']:g}\n" + opa("MK", "mstm", "mkn", "mko", part=mk["part"]) + f"CMKF mko mkn {D.LOOP['Cfb']:g}\nRMKF mko mkn {mk['Rf']:g}\nRMKG mkn 0 {mk['Rg']:g}\n"
          + f"CMKO mko mst2 {mti:g}\n" + pot("MST2", "mtp2", "mw", "0", D.MASTER_POT, P["master"]) + f"RMSTL2 mw 0 {mk['Lf2']:g}")
    else: a(dual("MST", "mtop" if mti else "mx", "mw", D.MASTER_POT, P["master"], D.MASTER_LF))

    # ------------------------------------------------ power: J201 pair into the LM3886 (current feedback), speaker
    d = D.DRV
    a(f"CC4 mw g4a {d['Cc']:g}\nRL4 g4a 0 {d['Rleak']:g}\nRG4B g4b 0 10k\nJQ4A d4a g4a s4 J201\nJQ4B d4b g4b s4 J201\n" + tail("4", "drv", d['Rt']))   # (the tail to the regulated -15 V)
    hp = getattr(D, "PAHP", None)
    pa = D.PA
    if hp:   # (2026-12-15) the infrasonic Sallen-Key: CO4 (C1) into CPH2 (C2) to the op-amp's + input pin, RIN4 (R2) to ground, RPH1 (R1) to its output
        a(f"RD4A vj d4a {d['Rd']:g}\nRD4B vj d4b {d['Rd']:g}\nCO4 d4b phx {hp['C1']:g}\nCPH2 phx pin {hp['C2']:g}\nRIN4 pin 0 {d['Rin']:g}\n"
          f"RPH1 phx pho {hp['R1']:g}")
        sh = getattr(D, "PAHP_SHELF", None)
        if sh:   # (2026-12-16) the output inductor's correction: the stage's op-amp as a shelving non-inverting stage
            a(opa("PH", "pin", "phn", "pho", part=hp["part"]) + f"CPHF pho phn {D.LOOP['Cfb']:g}\nRPHF pho phn {sh['Rf']:g}\nRPHG phn phg {sh['Rg']:g}\nCPHG phg 0 {sh['C']:g}")
        else: a(opa("PH", "pin", "pho", "pho", part=hp["part"]))
        a(f"RPAI pho pinp {pa['Rin_ser']:g}\nCPAI pinp 0 {pa['Cin']:g}\nXPA pinp pn po vps vns {D.PA_CARD}")
    else:
        a(f"RD4A vj d4a {d['Rd']:g}\nRD4B vj d4b {d['Rd']:g}\nCO4 d4b pin {d['Cout']:g}\nRIN4 pin 0 {d['Rin']:g}")
        a(f"RPAI pin pinp {pa['Rin_ser']:g}\nCPAI pinp 0 {pa['Cin']:g}\nXPA pinp pn po vps vns {D.PA_CARD}")
    a(f"RPF po pn {pa['Rf']:g}\nRPG pn pg {pa['Rg']:g}\nCPG pg sk {pa['Cg']:g}\nRZ po zb {pa['Zr']:g}\nCZ zb 0 {pa['Zc']:g}")
    nu = getattr(D, "OFFSET_NULL", None)   # (2026-12-24) the offset trimmer
    if nu: a(f"RNUA vp15 nuw {max(nu['R'] * (1 - nu['w']), 1):g}\nRNUB nuw vn15 {max(nu['R'] * nu['w'], 1):g}\nRNUW nuw pg {nu['Rw']:g}")
    sp = D.speaker_network()
    po_ = getattr(D, "PA_OUT", None)   # (2026-12-16) the output L || R after the speaker switch: the speaker's hot terminal is then spj
    sp_t = "spj" if po_ else "spa"
    if po_: a(f"VISPK po spa 0\nLOUT spa slx {po_['L']:g}\nRLDC slx spj {po_['DCR']:g}\nROUT spa spj {po_['R']:g}")
    else: a("VISPK po spa 0")
    a(f"RSRE {sp_t} spb {sp['Re']:.6g}\nLSL1 spb spc {sp['L1']:g}\nLSL2 spc spd {sp['L2']:g}\nRSL2 spc spd {sp['R2']:g}")
    a(f"RSES spd sk {sp['Res']:.6g}\nLSES spd sk {sp['Lces']:.6g}\nCSES spd sk {sp['Cmes']:.6g}\nRSNS sk 0 {pa['Rsense']:g}")
    z, x = D.SAG, P["sag"]   # Sag: rectifier, fixed time, the knob's amplifier, Rk into the driver pair's sources. DDP3: a dead amplifier at -14 V would raise the pair's tail and leave over 1.5 V of DC on the speaker after a chord, enough to trip the detector. CDPS: the wiring's few pF, no parts; without them the solver stalls when the rectifier turns over
    a(f"RDP1 sk dpa {z['Rr']:g}\nRDP2 dph dpa {z['Rr']:g}\nDDP1 dpo dph BAV199\nDDP2 dpa dpo BAV199\nCDP1 dpo dpa {z['Cr']:g}\nRDP3 sk dpb {z['Rr']:g}\nRDP4 dph dpb {z['Rr2']:g}\nRDP5 dps dpb {z['Rf']:g}\nCDP2A dps dpb {z['Cf']:g}\nCDP2B dps dpb {z['Cf']:g}\n"
      + opa("DPA", "0", "dpa", "dpo", part="OPA4140") + opa("DPB", "0", "dpb", "dps", part="OPA4140") + opa("DPC", "0", "dpc", "dpw", part="OPA4140") + (opa("DPD", "0", "dpd", "dpd", part="OPA4140") if D.Q2_BEFORE else "")
      + f"RDP6 dps dpc {z['Rin']:g}\nCDP3 dpw dpc {z['Cr']:g}\nRDPA dpw dpc {max(x * z['Pot'], 1):g}\nRDPX dpw dpc {z['Rpar']:g}\nRDPB dpw dpe {max((1 - x) * z['Pot'], 1):g}\nRDPL dpw dpe {z['RL']:g}\nDDP3 0 dpe BAV199\nCDPS1 dph 0 10p\nCDPS2 dpa 0 5p\nCDPS3 dpb 0 5p\nCDPS4 dpc 0 5p\nRDPK dpe s4 {z['Rk']:g}")
    s = "\n".join(t) + "\n"
    if heat: assert temp is not None
    if JFET == "J201MX": s = cards(s, jfets, heat, temp)
    elif jfets: s = spread(s, jfets)
    if heat: s = heated(s, heat)
    if temp is not None: s += f".temp {temp:g}\n"
    if offset: s = offsets(s, offset)
    s += "".join(f"* corner {c}\n" for c in (["supply=stiff"] if supply == "dc" else []) + ["speakerswitch=none"] + ([] if tank_file else ["tank=silent"]))   # what this deck leaves out, in its stamp
    return Deck(ngrun.register("netlist.build", s))

if __name__ == "__main__":
    print(build())
