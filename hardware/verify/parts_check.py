"""Every element of the netlist has a part, or a declared reason (parts.csv) (SPDX-License-Identifier: AGPL-3.0-or-later), 2026-12-24.   parts_check.py [selftest | DECK.cir ...]
Walked: the signal deck, the transformer deck with real rails, the power events' deck (power.py) as it stands and as power_cycle.py runs it, every position of Clip and the protection's fault forms' base. Each element must meet exactly one row; a part's value must be
the netlist's (0.5 %) and its type the netlist's; a row that meets no element is stale. An element nobody declared (a soft start's resistor, say) is a FAIL. With deck files (power_cycle.py's own), those are walked
instead, outside their .subckt blocks; a power event's row counts only from a deck that passes."""
import csv, fnmatch, os, re, sys
HERE = os.path.dirname(os.path.abspath(__file__)); HW = os.path.dirname(HERE); sys.path[:0] = [HW, os.path.join(HW, "spice")]; sys.path.insert(0, HERE); import netlist as N, power as PW, power_cycle as PC
SUF = dict(p=1e-12, n=1e-9, u=1e-6, m=1e-3, k=1e3, meg=1e6)
def num(s):
    m = re.fullmatch(r"([-+]?[\d.]+(?:e[-+]?\d+)?)(meg|[pnumkM])?", s, re.I if s.lower().endswith("meg") else 0); assert m, s; return float(m[1]) * {None: 1, "M": 1e6, **SUF}.get(m[2].lower() if m[2] and m[2].lower() == "meg" else m[2])
def top(t):
    o, d = [], 0
    for l in t.split(".control")[0].splitlines():
        d += l.lower().startswith(".subckt")
        if l and l[0].isalpha() and not d: o.append(l)
        d -= l.lower().startswith(".ends")
    return o
def forms():
    f = {"signal": top(N.build({}, supply="dc")), "transformer": top(N.build({}, supply="xfmr", rails="real")), "power events": top(PW.build({})), "power_cycle.py": top(PW.build({}, envelope=PC.envelope(), switch=True, mute=True))}
    f.update({f"Clip {j}": top(N.build(dict(clip=j), supply="dc")) for j in range(N.D.CLIP_TOP + 1)}); return f
TIGHT = {"RPDX", "RS1X", "RS1AF", "RS1DT", "RPD0", "RS1AG", "RS1G", "RS1C", "RS1DB"}   # Clip's ladders and the fixed resistors they work against: 0.1 % (DESIGN.md, "Clip"); the parts list has to say so for these and for no other of Clip's stage
def rows(): return [r for r in csv.reader(open(os.path.join(HW, "parts.csv")), delimiter=";") if r and not r[0].startswith("#")]
def typ(l):
    w = [x for x in l.split() if "=" not in x]; c = w[0][0].upper()
    if c in "RCL": return num(w[-1])
    return {"MB393": "LM393B", "MBREF": "LM4050", "LM4040_10": "LM4040-10", "LM3886P": "LM3886", "J201MX": "J201"}.get(w[-1], re.sub(r"^D(?=1N)", "", w[-1]))
def check(F, R):
    bad, used = [], set()
    for nm, D in F.items():
        for l in D:
            n = re.sub(r"^XJ", "J", l.split()[0]); hit = [i for i, r in enumerate(R) if any(fnmatch.fnmatchcase(n, p) for p in r[0].split())]
            if len(hit) != 1: bad.append(f"{n} ({nm}): " + ("no part and no reason" if not hit else "declared twice")); continue
            used.add(hit[0]); kind, v = R[hit[0]][1:3]; said = "0.1 %" in ";".join(R[hit[0]][3:])
            if n in TIGHT and not said: bad.append(f"{n} ({nm}): the parts list doesn't say 0.1 %")
            if n.startswith(("RS1", "RPD")) and n not in TIGHT and said: bad.append(f"{n} ({nm}): the parts list says 0.1 %, the design does not")
            if kind == "why" or v == "var": continue
            t = typ(l)
            if not (abs(t / num(v) - 1) < .005 if isinstance(t, float) else t == v): bad.append(f"{n} ({nm}): the netlist has {t}, the parts list {v}")
    bad += [f"{r[0]}: meets no element" for i, r in enumerate(R) if i not in used]; return list(dict.fromkeys(re.sub(r" \(Clip \d+\)", " (Clip)", b) for b in bad))
if __name__ == "__main__":
    decks = [a for a in sys.argv[1:] if a != "selftest"]
    if decks:
        b = [x for x in check({os.path.basename(a): top(open(a).read()) for a in decks}, rows()) if "meets no element" not in x]; print("\n".join("  FAIL  " + x for x in b)); print("parts_check, decks:", f"{len(b)} FAIL" if b else "PASS"); sys.exit(bool(b))
    F, R = forms(), rows(); b = check(F, R)
    if "selftest" in sys.argv:
        x = F["transformer"]; n = 0; ch = lambda a, q: [re.sub(a, q, l) for l in x]
        for nm, a in (("a soft start's resistor", (dict(F, transformer=x + ["RSOFT xa xs 47"]), R)), ("a changed value", (dict(F, transformer=ch(r"^(RPH1 .*) \S+$", r"\1 8060")), R)), ("a different op-amp", (dict(F, transformer=ch(r"^(XPH .*) OPA2140$", r"\1 OPA2134")), R)),
                      ("a row dropped from the list", (F, [r for r in R if r[0] != "RD1"])), ("a stale row", (F, R + [["RNOSUCH", "part", "1k", ""]])), ("a Clip resistor without its 0.1 %", (F, [x[:3] + [x[3].replace("0.1 %", "1 %")] if x[0] == "RPD0" else x for x in R]))): r = [q for q in check(*a) if q not in b]; n += not r; print(f"  {'caught' if r else 'MISSED'}: {nm}: {(r or [''])[0]}")
        print(f"parts_check selftest: {n} missed"); sys.exit(bool(n))
    print("\n".join("  FAIL  " + x for x in b)); print("parts_check:", f"{len(b)} FAIL" if b else f"PASS: {len({l.split()[0] for D in F.values() for l in D})} elements in {len(F)} forms, each a part or a declared reason"); sys.exit(bool(b))
