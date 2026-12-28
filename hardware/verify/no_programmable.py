"""no_programmable.py: the amp ships no controller (2026-12-09: no MCU, no digital pots; every curve from standard parts and
trimmers; Rickhouse's Clip ruled plain analog 2026-12-07). Adapted 2026-12-16 from UH-20's kept check of the same name (uh20-lmk
hardware/verify/no_programmable.py, aaf4e13): the same families, logic and class words; Rickhouse's own BOM sources.

FAILs if the BOM or the netlist contains a digital pot, a microcontroller, a DAC, an ADC, a digitally set gain or any other
programmable part, found two ways:
  - by part-number family (FAMILIES below: Microchip MCP4xxx pots and DACs, Analog Devices AD5xxx / AD8400 pots, TI PGA23xx / TPL0
    / DACxxxx / ADSxxxx, Renesas X9C / ISL22-23, Maxim DS1xxx / MAX54xx pots, AVR / PIC / STM32 / ESP32 / RP2040 / MSP430 MCUs,
    EEPROM, CPLD / FPGA);
  - by class (CLASSES below: the words controller, microcontroller, MCU, firmware, digital pot, digitally set, DAC, ADC, SPI, I2C).
Rickhouse's BOM sources: the README's "Parts list (one amp)" table (each row's Section is a class field, its Parts cell a part
field) and the prose under that heading (text); the speaker-switch block's bom() rows (part number: part; maker, rating, role: text);
with --extra FILE, a markdown file's "Parts-list changes" section (each bullet a part field: the staged design's additions). The
netlist: netlist.build() at the defaults and at the hot corner with the real supply, element lines as part fields and comment lines
as text; with --netlist-dir DIR, design.py / netlist.py / spice/ are taken from DIR first (the staged design), and DIR/spice/
short_detect.py's fragment is scanned too when it exists.
A hit in a part field or a class field FAILs; one in text (a description, note or netlist comment) is listed for REVIEW. 74HC / CD40
logic is reported too (it exists only to serve a controller).

usage: no_programmable.py [--quiet] [--netlist-dir DIR] [--extra FILE]   exit 1 on any FAIL
"""
import os, re, sys
H = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(H)
args = sys.argv[1:]
def opt(name):
    return args[args.index(name) + 1] if name in args else None
NDIR, EXTRA = opt("--netlist-dir"), opt("--extra")
if NDIR:
    sys.path.insert(0, os.path.join(NDIR, "spice"))
    os.environ.setdefault("RH_PAHP", "staged"); os.environ.setdefault("RH_PAOUT", "on")
sys.path.insert(1 if NDIR else 0, os.path.join(ROOT, "spice")); sys.path.insert(0, ROOT)
if NDIR: sys.path.insert(0, NDIR)
FAMILIES = [r"MCP4[0-9]{1,2}[A-Z0-9]*", r"MCP41HV\w*", r"AD5[0-9]{3}\w*", r"AD84[0-9]{2}\w*", r"PGA23[0-9]{2}\w*", r"PGA4311\w*",
            r"TPL0[0-9]{3}\w*", r"DAC[0-9]{3,4}\w*", r"ADS[0-9]{3,4}\w*", r"X9C[0-9]{3}\w*", r"ISL2[23][0-9]{3}\w*", r"DS1[0-9]{3}\w*",
            r"MAX54[0-9]{2}\w*", r"AT ?MEGA\w*", r"ATTINY\w*", r"ATXMEGA\w*", r"PIC1[0-9]F\w*", r"PIC32\w*", r"STM32\w*", r"ESP32\w*",
            r"RP2040\w*", r"MSP430\w*", r"24LC[0-9]+\w*", r"EPM[0-9]+\w*", r"ICE40\w*", r"XC[0-9]S\w*"]
LOGIC = [r"74HC[0-9]+\w*", r"SN74\w+", r"CD40[0-9]{2}\w*"]
CLASSES = [r"\bcontroller\b", r"\bmicrocontroller\b", r"\bMCU\b", r"\bfirmware\b", r"\bdigital[- ]pots?\b", r"\bdigitally set\b",
           r"\bDAC\b", r"\bADC\b", r"\bSPI\b", r"\bI2C\b"]
FAM = re.compile(r"\b(" + "|".join(FAMILIES) + r")\b", re.I)
LOG = re.compile(r"\b(" + "|".join(LOGIC) + r")\b", re.I)
CLS = re.compile("|".join(CLASSES), re.I)
hits = []; scanned = {}
def scan(where, text, field):
    """field: 'part' (FAIL on a family or a class word), 'class' (FAIL on a class word), 'text' (REVIEW only)"""
    src = re.split(r"[:\[]", where)[0]; scanned[src] = scanned.get(src, 0) + 1
    st = "REVIEW" if field == "text" else "FAIL"
    if field in ("part", "text"):
        for m in FAM.finditer(text): hits.append((st, "part family", m.group(0), where, text))
        for m in LOG.finditer(text): hits.append((st, "logic for a controller", m.group(0), where, text))
    for m in CLS.finditer(text): hits.append((st, "class", m.group(0), where, text))

# the README's parts list
inpl = False
for i, line in enumerate(open(os.path.join(ROOT, "README.md")), 1):
    if line.startswith("## "): inpl = line.startswith("## Parts list"); continue
    if not inpl: continue
    if line.startswith("| ") and not line.startswith(("| Section", "|---")):
        c = [x.strip() for x in line.strip().strip("|").split("|")]
        scan(f"README.md:{i} section", c[0], "class")
        for cell in c[1:]: scan(f"README.md:{i} parts", cell, "part")
    elif line.strip(): scan(f"README.md:{i}", line.strip(), "text")
# the speaker-switch block's own rows
import speaker_switch as SW
for r_i, r in enumerate(SW.bom(27.3, 30.0)):   # (qty, maker, part, description with its source, role)
    scan(f"speaker_switch.bom()[{r_i}] part", str(r[2]), "part")
    for k in (1, 3, 4): scan(f"speaker_switch.bom()[{r_i}][{k}]", str(r[k]), "text")
# the staged additions
if EXTRA:
    ins = False
    for i, line in enumerate(open(EXTRA), 1):
        if line.startswith("## "): ins = "Parts-list changes" in line; continue
        if ins and line.strip(): scan(f"{os.path.basename(EXTRA)}:{i}", line.strip(), "part")
# the netlist
import netlist as N, design as D
nets = [("defaults", dict(D.DEFAULTS)), ("every knob at 10", {k: 10.0 for k in D.DEFAULTS})]
for lab, kn in nets:
    try: net = N.build(kn, source="pickup", supply="xfmr")
    except Exception as e: print(f"  note: netlist {lab} not built ({e})"); continue
    for i, line in enumerate(net.splitlines(), 1):
        com = line.lstrip().startswith("*")
        scan(f"netlist[{lab}]:{i}{' (comment)' if com else ''}", line.strip(), "text" if com else "part")
if NDIR and os.path.exists(os.path.join(NDIR, "spice", "short_detect.py")):
    import short_detect as SD
    for i, line in enumerate(SD.fragment().splitlines(), 1):
        com = line.lstrip().startswith("*")
        scan(f"short_detect.fragment():{i}{' (comment)' if com else ''}", line.strip(), "text" if com else "part")

seen, rows = set(), []
for h in hits:
    k = (h[1], h[2].upper(), h[3])
    if k not in seen: seen.add(k); rows.append(h)
quiet = "--quiet" in args
by = {}
for st, kind, what, where, text in rows: by.setdefault((st, kind, what.upper()), []).append((where, text))
nf = len({k for k in by if k[0] == "FAIL"}); nr = len(by) - nf
print("scanned: " + ", ".join(f"{k} {v}" for k, v in scanned.items()))
print(f"no_programmable: {len(rows)} hits; {nf} distinct FAIL, {nr} distinct REVIEW (named in descriptions / comments only)")
for (st, kind, what), places in sorted(by.items()):
    print(f"  {st:6s} {kind:24s} {what:22s} {len(places):3d} place(s); first: {places[0][0]}")
    if not quiet:
        for where, text in places[:6]: print(f"          {where}: {text[:150]}")
print(f"no_programmable: {nf} FAIL, {nr} REVIEW")
sys.exit(1 if nf else 0)
