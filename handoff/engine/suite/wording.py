"""wording.py [-v]: which self-tests match on a row's message (its detail) and not on the verdict and the row's name, and whether the words still exist in the code that prints them. Run it in this folder.
-v lists every match; "not" marks the kind that passes silently when the wording moves (words that must not appear): write those with amp_sanity.lacks(), which fails when nothing prints the words any more; "not, paired" has a
match in the same self-test that needs the same words, so a moved wording fails there."""
import ast, sys, re, glob
tot = {}; stale = []
for f in ("amp_sanity.py", "perceptual.py", "check_samples.py"):
    s = open(f).read(); t = ast.parse(s); fn = [n for n in t.body if isinstance(n, ast.FunctionDef)]
    st = [n for n in fn if "selftest" in n.name]; lines = s.splitlines(); body = "\n".join(l for i, l in enumerate(lines, 1) if not any(n.lineno <= i <= n.end_lineno for n in st))
    lits = " ".join(c.value for n in t.body if n not in st for c in ast.walk(n) if isinstance(c, ast.Constant) and isinstance(c.value, str))   # words outside the self-tests, f-string pieces included
    for n in st:
        names = {}   # name -> str constants assigned (FT = "...", tuples in for loops)
        for c in ast.walk(n):
            if isinstance(c, ast.Assign) and isinstance(c.value, ast.Constant) and isinstance(c.value.value, str): names.update({x.id: [c.value.value] for x in c.targets if isinstance(x, ast.Name)})
            if isinstance(c, (ast.For, ast.comprehension)) and isinstance(c.target, ast.Tuple) and isinstance(c.iter, (ast.Tuple, ast.List)):
                for i, e in enumerate(c.target.elts):
                    if isinstance(e, ast.Name): names.setdefault(e.id, []).extend(r.elts[i].value for r in c.iter.elts if isinstance(r, (ast.Tuple, ast.List)) and i < len(r.elts) and isinstance(r.elts[i], ast.Constant) and isinstance(r.elts[i].value, str))
            if isinstance(c, (ast.For, ast.comprehension)) and isinstance(c.target, ast.Name) and isinstance(c.iter, (ast.Tuple, ast.List)): names.setdefault(c.target.id, []).extend(e.value for e in c.iter.elts if isinstance(e, ast.Constant) and isinstance(e.value, str))
        flow = {id(q) for c in ast.walk(n) if isinstance(c, ast.If) for q in ast.walk(c.test)}   # an if's test chooses what is checked, it doesn't check
        for c in ast.walk(n):
            if not (isinstance(c, ast.Compare) and len(c.ops) == 1 and isinstance(c.ops[0], (ast.In, ast.NotIn))): continue
            r = ast.unparse(c.comparators[0]); l = c.left; w = [l.value] if isinstance(l, ast.Constant) and isinstance(l.value, str) else names.get(l.id, []) if isinstance(l, ast.Name) else []
            if "case" in r or "check" in r or not w or id(c) in flow or re.match(r"^\(|^\[|^\{|^set\(", r) : continue   # set(..): a row's name or an argument, not a message
            neg = isinstance(c.ops[0], ast.NotIn)
            for v in w:
                if " " not in v and "[" not in v and len(v) < 6: continue
                tot.setdefault((f, n.name), []).append((c.lineno, neg, v, r)); ok = v in lits or v in body or (re.sub(r"[-\d.]+", "", v).strip() and all(q in lits for q in re.split(r"[-\d.]+", v) if len(q) > 3))
                if not ok: stale.append((f, n.name, c.lineno, neg, v, r))
print(sum(map(len, tot.values())), "matches on words, in", len(tot), "self-tests"); print("\nwords no code outside the self-tests contains as one piece:")
for q in stale: print("  %s %s:%d %s %r in %s" % (q[0], q[1], q[2], "NOT" if q[3] else "", q[4][:110], q[5][:60]))
if "-v" in sys.argv:
    for k, v in tot.items(): print(k[1], len(v)); [print("   ", l, ("not, paired" if any(w == q and not h for _, h, q, _ in v) else "not") if g else "", repr(w[:100])) for l, g, w, _ in v]
