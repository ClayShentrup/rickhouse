"""One hash for the circuit ngspice is given, whatever the source text looks like (SPDX-License-Identifier: AGPL-3.0-or-later), 2026-12-25, after the family's Hanwell.
Both registered builders' decks over the settings and forms the checks use, each .include replaced by its file's own lines, comments, blanks and paths dropped, and every constant of design.py.
Two trees with the same hash are the same circuit: a comment, a rename in the Python or a moved file does not void a kept result, one changed value does.
    deckhash.py          the hash, and how many decks and constants are in it
    deckhash.py --test   a scratch copy of the tree, one change each: every kind of value must move it, comments and the path must not"""
import hashlib, json, os, random, re, shutil, subprocess, sys, tempfile
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE)); SP = HERE
clean = lambda t: [re.sub(r"\s+", " ", re.sub(r"\s\$ .*$|\s;.*$", "", l)).strip() for l in t.splitlines() if l.strip() and not l.lstrip().startswith("*")]
_LIB = {}; _KEPT = {}
def flat(t, base=SP):
    """the deck's own lines and those of every file it includes, a relative path being beside the file that names it"""
    o = []
    for l in clean(t):
        m = re.match(r"(?i)\.(include|lib)\s+\"?([^\"\s]+)", l)
        if not m: o.append(l); continue
        f = os.path.realpath(m[2] if os.path.isabs(m[2]) else os.path.join(base, m[2]))
        if f not in _LIB: _LIB[f] = flat(open(f).read(), os.path.dirname(f))
        o += _LIB[f]
    return o
def of(text):
    """the hash of one deck"""
    return hashlib.sha256("\n".join(flat(text)).encode()).hexdigest()[:16]
def decks(D, N, PW):
    K = list(D.DEFAULTS); r = random.Random(7); A = [{}] + [{k: v} for k in K for v in (0, 10)] + [{"clip": c} for c in range(1, D.CLIP_TOP + 1)] + [{k: (r.randint(0, D.CLIP_TOP) if k == "clip" else round(r.uniform(0, 10), 2)) for k in K} for _ in range(20)]
    hot = dict(gain=10, treble=10, bass=10, master=10, clip=0, shade=0, reverb=0, sag=0); J = {q: dict(beta=0.92, vp=-1.09) for q in ("Q2", "Q5")}
    for kn in A:
        for f in (dict(supply="dc"), dict(supply="dc", source="jack"), dict(supply="xfmr"), dict(supply="xfmr", rails="real")): yield N.build(kn, **f)
        yield PW.build(kn)
    for f in (dict(jfets=J), dict(temp=0), dict(temp=50), dict(temp=25, heat={"Q2": 50}), dict(offset=1), dict(offset=-1), dict(rails="noisy")): yield N.build({}, supply="dc", **f)
    yield N.build({}, supply="xfmr", rails="real", ground="ct_on_signal")
    for f in (dict(load=8), dict(load=4), dict(load=3.2), dict(mains=0.9), dict(mains=1.1), dict(cres=0.8), dict(pa_card="LM3886_IQMAX"), dict(smooth=True), dict(mute=False, trip=None, switch=False), dict(rw=0.434, vreg=3.0), dict(offset=1), dict(offset=-2), dict(beta=260),
              dict(mute_ic=-18.0, mute_settle=(-18.0, 1.0)), dict(fault=(1, 1.0))): yield PW.build(hot, **f)
def tree():
    if SP not in sys.path: sys.path.insert(0, SP)
    import design as D, netlist as N, power as PW
    assert os.path.realpath(D.__file__).startswith(os.path.realpath(ROOT)), D.__file__
    h = [of(t) for t in decks(D, N, PW)]; c = {k: repr(v) for k, v in sorted(vars(D).items()) if not k.startswith("_") and isinstance(v, (int, float, str, tuple, list, dict)) and ROOT not in repr(v)}
    return hashlib.sha256(json.dumps([h, c]).encode()).hexdigest()[:16], len(h), len(c)
def kept():
    """tree()'s hash, kept beside the results under a hash of the sources' text and the RH_* settings, so that it is built once per change"""
    h = hashlib.sha256(json.dumps(sorted((k, v) for k, v in os.environ.items() if k.startswith("RH_"))).encode())
    for f in sorted(x for x in os.listdir(SP) if x.endswith((".py", ".lib", ".txt"))): h.update(f.encode() + open(os.path.join(SP, f), "rb").read())
    k = h.hexdigest()[:16]
    if k in _KEPT: return _KEPT[k]
    cd = os.path.join(ROOT, "work", "cache"); os.makedirs(cd, exist_ok=True); f = os.path.join(cd, f"deckhash_{k}.txt")
    if os.path.exists(f): _KEPT[k] = open(f).read().strip(); return _KEPT[k]
    _KEPT[k] = tree()[0]; t = f"{f}.{os.getpid()}"; open(t, "w").write(_KEPT[k] + "\n"); os.replace(t, f); return _KEPT[k]
def test():
    d = tempfile.mkdtemp(prefix="deckhash_"); S = os.path.join(d, "t"); bad = 0
    def fresh():
        shutil.rmtree(S, ignore_errors=True)
        for x in ("hardware", "tools"): shutil.copytree(os.path.join(ROOT, x), os.path.join(S, x), ignore=shutil.ignore_patterns("__pycache__", "*.png", "*.npy"))
        if os.path.exists(os.path.join(ROOT, "treestamp.json")): shutil.copy(os.path.join(ROOT, "treestamp.json"), S)
    def h():
        p = subprocess.run([sys.executable, os.path.join(S, "hardware", "spice", "deckhash.py")], capture_output=True, text=True); assert p.returncode == 0, p.stderr[-900:]; return p.stdout.split()[1]
    fresh(); base = h(); here = tree()[0]; bad += base != here; print("PASS" if base == here else "FAIL", "the untouched copy at another path:", base)
    num = lambda rx: (rx, lambda m: m[1] + repr(float(m[2]) * 1.01))
    T = [("the sense resistor", "design.py", *num(r"(Rsense=)([\d.e+-]+)"), 1), ("a resistor of Sag's circuit", "design.py", *num(r"(\bRk=)([\d.e+-]+)"), 1), ("the reservoirs", "design.py", *num(r"(?m)(^C_RES\s*=\s*)([\d.e+-]+)"), 1),
         ("a diode's N", "models.lib", *num(r"(?i)(TLHR5400 D\(IS=\S+ N=)([\d.]+)"), 1), ("the chip's quiescent current", "models.lib", *num(r"(?i)(\biq=)([\d.]+)"), 1), ("the J201's intercept", "models.lib", *num(r"(?i)(vto=-)([\d.]+)"), 1),
         ("a number in the op-amp macro", "opamp_macro.lib", *num(r"(?m)(^R\w+ \S+ \S+ )([\d.]+)(?=\s*$)"), 1), ("a value typed in netlist.py", "netlist.py", "CDPS1 dph 0 10p", lambda m: "CDPS1 dph 0 11p", 1), ("a value typed in power.py", "power.py", r"0\.35m\) / 0\.075m", lambda m: "0.36m) / 0.075m", 1),
         ("the speaker switch's part", "speaker_switch.py", *num(r"(IRLB4030 VDMOS\(Vto=)([\d.]+)"), 1), ("a card no deck uses", "speaker_switch.py", *num(r"(Q2N5551 NPN\(Is=2\.511f Xti=3 Eg=1\.11 Vaf=100 Bf=)([\d.]+)"), 0), ("a comment in models.lib", "models.lib", r"(?m)^\* ", lambda m: "* changed: ", 0), ("a comment in design.py", "design.py", r"(?m)^# ", lambda m: "# changed: ", 0), ("a new comment in netlist.py", "netlist.py", r"(?m)^def src_hash", lambda m: "# changed\n" + m[0], 0)]
    for name, f, a, b, want in T:
        fresh(); p = os.path.join(S, "hardware", "spice", f); s = open(p).read(); t, n = re.subn(a, b, s, count=1)
        if n != 1 or t == s: print("FAIL", name, "- the test finds nothing to change in", f); bad += 1; continue
        open(p, "w").write(t); g = h(); ok = (g != base) == bool(want); bad += not ok; print("PASS" if ok else "FAIL", name, "->", g, "(must move)" if want else "(must not)", flush=True)
    shutil.rmtree(d); print(f"deckhash test: {'PASS' if not bad else 'FAIL'}, {bad} of {len(T) + 1} wrong"); return bad
if __name__ == "__main__":
    if "--test" in sys.argv: sys.exit(bool(test()))
    a, n, c = tree(); print(f"deckhash {a}  {n} decks, {c} constants")
