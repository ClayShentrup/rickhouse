"""Every part's leakage at 70 C, the whole amp (SPDX-License-Identifier: AGPL-3.0-or-later), 2026-12-25: each diode, LED, transistor, JFET, MOSFET, op-amp and comparator in a deck has its sheet-maximum leakage or
input current and each capacitor its insulation's bound (spice/leak.py, clip_turn.py caps()), or stands in LISTED with its reason; anything else stops the run (require()). offstate_rh.py calls it for the protection's deck.
Alone, it puts all of them into the amp's DC deck at 70 C (spice/netlist.py) and reads what they do together: a semiconductor's leakage one way (cathode to anode, drain to gate), anything from nothing to its
full-voltage maximum whatever voltage it stands at (two alike needn't leak alike); an op-amp input's either way; for each reading the worst of them. Each current's effect is solved on its own first, the worst set is picked for each reading, up and down, and that whole
case is solved again.
  hotparts.py [clip=0,6,11] [sag=0,10]"""
import os, re, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [HERE, os.path.join(HERE, "../spice")]
import leak
CORNER = "sheet70"
LISTED = {   # model: why no figure is needed
    "LM3886": "its input current and offset, with their change over the case's temperature, are offset_dc.py's; its output stage can't leak into a node it drives",
    "LM3886P": "the same chip with its under-voltage pin",
    "ESDI": "the op-amps' own input and output steering diodes: inside the sheet's input current, counted there",
    "MBREF": "a shunt reference always in conduction; its change with temperature is in mute_block.corners()",
    "DMBREF": "the reference's own forward diode, inside the part",
    "LM4040_10": "a shunt reference always in conduction; its change with temperature is in q2rest.py's sum",
    "VOM1271": "the photovoltaic driver: its output at 70 C and the lowest LED current is speaker_switch.py's worst corner; dark, it gives no current",
}
WRAPPED = {"SPKSW": "the speaker switch: its MOSFETs, driver and clamp are read inside its subcircuit"}
def parts(deck, lib=None):
    """[(where, name, kind, model, nodes)] of every semiconductor, op-amp and other active part of a deck, inside its own subcircuits too"""
    text = deck + "\n" + (open(lib).read() if lib else ""); cards = {x.upper() for x in re.findall(r"^\.model\s+(\S+)", text, re.M | re.I)}; out = []; sub = ""
    for l in deck.splitlines():
        w = l.split()
        if not w or l[0] in "*+": continue
        if w[0].lower() == ".subckt": sub = w[1]
        elif w[0].lower() == ".ends": sub = ""
        k = w[0][0].upper()
        if k not in "DQJMX" or sub.startswith("J201MX_"): continue   # a J201's own copy at its temperature (netlist.cards()): one part
        n = [re.sub(r"^J201MX_\w+$", "J201MX", x) for x in w[1:] if "=" not in x]
        if k == "X": m, nodes = n[-1], n[:-1]
        else:
            i = next((i for i, x in enumerate(n) if x.upper() in cards or x in LISTED), None)
            if i is None: raise SystemExit(f"hotparts: {w[0]} has no model card in this deck: {l}")
            m, nodes = n[i], n[:i]
        out.append((sub, w[0], k, m, nodes))
    return out
def require(deck, lib=None):
    """stops unless every active part of the deck has a leakage figure, an input-current figure or a line in LISTED; returns parts()"""
    ps = parts(deck, lib); inside = {s for s, *_ in ps if s}; miss = {}
    for s, n, k, m, _ in ps:
        a = leak.ALIASES.get(m, m)
        if m in LISTED or s in LISTED or s in leak.ALIASES or a in leak.SHEET or a in leak.INPUT or (m in WRAPPED and m in inside): continue
        miss.setdefault(m, []).append((s + "/" if s else "") + n)
    if miss: raise SystemExit("hotparts: STOP, no leakage figure and no line in LISTED for " + "; ".join(f"{m} ({', '.join(v)})" for m, v in sorted(miss.items())))
    return ps
def elements(ps):
    """[(name, from, to, amps, either way)] for a deck's top-level parts"""
    o = []
    for s, n, k, m, w in ps:
        a = leak.ALIASES.get(m, m)
        if s: continue
        if k == "D" and a in leak.SHEET: o.append((n, w[1], w[0], leak.leak_amps(m, CORNER), False))
        elif k == "X" and a == "MMBFJ201": o.append((n, w[0], w[1], leak.leak_amps(m, CORNER), False))
        elif k == "X" and a in leak.INPUT: o += [(n + "p", "0", w[0], leak.input_amps(m, CORNER), True), (n + "n", "0", w[1], leak.input_amps(m, CORNER), True)]
    return o
def capacitors(deck):
    """([(name, from, to, "v(from,to)/ohms", False)], the line that names what is left out) for every capacitor of a deck: its leakage at 70 C follows the voltage across it"""
    import clip_turn as C
    c, out = C.caps(deck); return [(n, a, b, f"({'v(' + a + ')' if a != '0' else '0'}-{'v(' + b + ')' if b != '0' else '0'})/{r:.6g}", False) for n, (k, r, a, b) in c.items()], C.told(c, out)
def nodes(deck):
    """the top level's nodes between resistors, capacitors, diodes and subcircuits"""
    o, sub = set(), False
    for l in deck.splitlines():
        w = l.split(); sub = (sub or l.lower().startswith(".subckt")) and not l.lower().startswith(".ends")
        if not sub and w and w[0][0].lower() in "rcdx": o |= {x.lower() for x in (w[1:-1] if w[0][0].lower() == "x" else w[1:3]) if "=" not in x}
    return sorted(x for x in o if re.fullmatch(r"[a-z_]\w*", x))
def solve(deck, el, cases, run, seed=None):
    """the deck's operating point at 70 C with nothing added and in each case ({name: factor} on the elements' currents), as one DC sweep over the case number, so each starts from the last; a list of {node: V}"""
    f = lambda n: ",".join(f"{k},{c}" for k, c in enumerate([0.0] + [c.get(n, 0.0) for c in cases])); names = nodes(deck)
    L = [l for l in deck.splitlines() if l.strip().lower() != ".end"] + ["VCASE ncase 0 0"] + [f"BLK{n} {a} {b} I = {i if isinstance(i, str) else format(i, '.6g')}*pwl(v(ncase),{f(n)})" for n, a, b, i, _ in el]
    L += [f".nodeset v({n})={v:.9g}" for n, v in (seed or {}).items()] + [".temp 70", ".options abstol=1e-12 vntol=1e-7 reltol=1e-4", ".control", f"dc VCASE 0 {len(cases)} 1", "wrdata @D@/dc.txt " + " ".join(f"v({n})" for n in names), ".endc", ".end"]
    d, out = run("\n".join(L) + "\n", "hot"); z = [[float(x) for x in l.split()] for l in open(d + "/dc.txt") if l.strip()]
    if len(z) != len(cases) + 1: raise RuntimeError(f"{len(z)} operating points of {len(cases) + 1}\n" + out[-1500:])
    return [{f"v({n})": r[2 * k + 1] for k, n in enumerate(names)} for r in z]
READ = {"Q1 gate": "g1", "Q1 source": "s1", "Gain's wiper": "gaw", "Q2 gate": "g2", "Q2 drain": "d2", "Clip pair's input": "gja", "Clip's drive stage": "s1ai", "Clip's share stage": "s1o", "Clip's ceiling": "s1c",
        "Clip's output": "cw", "Shade JFET gate": "vg", "Shade summer": "so", "Shade envelope": "env", "Master's top": "mx", "Master stage": "mko", "driver pair's gate": "g4a", "LM3886 input": "pinp",
        "Sag's rectifier": "dph", "Sag's average": "dps", "Sag's output": "dpw", "Sag into the tail": "dpe", "speaker": "po"}
def check(deck, run, lib, label):
    cp, line = capacitors(deck); el = elements(require(deck, lib)) + cp; r = solve(deck, el, [{e[0]: 1.0} for e in el], run); b = r[0]; lost = [k for k, n in READ.items() if f"v({n})" not in b]; o = {}
    if lost: raise SystemExit(f"hotparts: no node for {lost}")
    S = {k: {e[0]: x[f"v({n})"] - b[f"v({n})"] for e, x in zip(el, r[1:])} for k, n in READ.items()}
    case = [{e[0]: (sg if S[k][e[0]] >= 0 else -sg) if e[4] else float(sg * S[k][e[0]] > 0) for e in el} for k in READ for sg in (1, -1)]; r2 = solve(deck, el, case, run, {k[2:-1]: v for k, v in b.items()})[1:]
    print(f"{label}: {len(el)} currents, the worst set for each reading; {line}")
    for i, (k, n) in enumerate(READ.items()):
        d = [r2[2 * i + j][f"v({n})"] - b[f"v({n})"] for j in (0, 1)]; top = sorted(S[k].items(), key=lambda t: -abs(t[1]))[:3]; o[k] = (b[f"v({n})"], *d)
        print(f"  {k:20s} at {b[f'v({n})']:+9.4f} V at 70 C; leakage moves it {1e3 * d[0]:+8.2f} / {1e3 * d[1]:+8.2f} mV; mostly " + ", ".join(f"{t} {1e3 * x:+.2f}" for t, x in top))
    return o
if __name__ == "__main__":
    import netlist as N
    from spice import run
    A = dict(a.split("=", 1) for a in sys.argv[1:]); L = lambda k, d: [float(x) for x in A.get(k, d).split(",")]
    for c in L("clip", "0,6,11"):
        for s in L("sag", "0,10"): check(N.build(dict(gain=10, master=10, treble=10, bass=10, shade=5, clip=int(c), sag=s), supply="dc", temp=70), run, N.MODELS, f"Clip {c:g}, Sag {s:g}")
