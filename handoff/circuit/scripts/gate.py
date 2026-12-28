"""gate.py ROOT MESSAGE_FILE KNOWN.json CHECK...   run every check in ROOT/hardware/verify, then commit; stops on anything that isn't a PASS or a known FAIL at its known figure.
CHECK = name or "name args". KNOWN = [[check, words that mark the row, figure, tolerance, why], ...]. --dry: no commit."""
import json, os, re, subprocess, sys
dry = "--dry" in sys.argv; A = [a for a in sys.argv[1:] if a != "--dry"]; R, MSG, K = os.path.abspath(A[0]), os.path.abspath(A[1]), json.load(open(A[2])); PY = sys.executable
git = lambda *a: subprocess.run(["git", "-C", R, *a], check=True, capture_output=True, text=True).stdout
def stop(s): print("GATE STOP: " + s); sys.exit(1)
new = [l for l in git("status", "--porcelain").splitlines() if l.startswith("??")]
if new: stop("untracked files, add or ignore them first: " + "; ".join(new))
git("add", "-u"); tree = git("write-tree").strip(); used = set()
if git("diff", "--name-only", "--diff-filter=U").strip(): stop("unmerged files")
for f in git("diff", "--cached", "--name-only", "--diff-filter=d").split():
    t = open(os.path.join(R, f), errors="replace").read()
    if re.search(r"/Users/|^<<<<<<< |^>>>>>>> |@[A-Z]{4,}@|@@[a-z]+@@", t, re.M): stop(f"home path, merge mark or placeholder in {f}")
src = subprocess.run([PY, "-c", "import sys; sys.path.insert(0,'../spice'); import netlist as N; print(N.src_hash())"], cwd=R + "/hardware/verify", check=True, capture_output=True, text=True).stdout.split()[-1]
for c in A[3:]:
    n, *a = c.split(); p = subprocess.run([PY, n + ".py", *a], cwd=R + "/hardware/verify", capture_output=True, text=True); out = (p.stdout + p.stderr).splitlines()
    if any(l.startswith("Traceback") for l in out): stop(f"{c}: " + out[-1])
    s = [l for l in out if re.match(n + r"\b.*\b(PASS|FAIL)", l)]
    if not s: stop(f"{c}: no summary line; last: {out[-1] if out else 'nothing'}")
    if "netlist " in s[-1] and src not in s[-1]: stop(f"{c}: read on another netlist: {s[-1]}")
    bad = [l for l in out if re.search(r"\bFAIL", l) and not re.match(r"\s*ngrun:", l) and l not in s]; known = []
    for l in bad:
        for k in K:
            if k[0] == n and k[1] in l and any(abs(float(x) - k[2]) <= k[3] for x in re.findall(r"-?\d+\.\d+", l)): known.append(k); break
        else: stop(f"{c}: a FAIL that isn't on the list: {l.strip()[:220]}")
    if ("FAIL" in s[-1] or p.returncode) and not known: stop(f"{c}: {s[-1]} (exit {p.returncode}), and no known row explains it")
    m = re.search(r"FAIL\D*(\d+) of", s[-1])
    if "FAIL" in s[-1] and m and int(m[1]) != len(known): stop(f"{c}: {m[1]} failed, {len(known)} known")
    print(f"{'known FAIL' if known else 'PASS'}: {s[-1]}"); [print(f"   {k[1]} {k[2]}: {k[4]}") for k in known]; sys.stdout.flush()
git("add", "-u")
if git("write-tree").strip() != tree: stop("the tree changed while the checks ran")
if dry: print("GATE OPEN (dry), netlist " + src); sys.exit()
git("commit", "-q", "-F", MSG); print(f"COMMITTED {git('rev-parse', 'HEAD').strip()} netlist {src}")
