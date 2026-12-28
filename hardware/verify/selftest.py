"""Rickhouse's fast tier (SPDX-License-Identifier: AGPL-3.0-or-later), 2026-12-17: the checks that must pass before any figure is
taken or any change is committed. Each is a short ngspice .op / .dc run or a static read; the whole tier takes a few minutes.
  models_check.py     every macro's output monotone in its input at every supply span (2026-12-15)
  macro_supply.py     every macro's supply pins: dead, half minimum, crossed, nominal, output funding, the sheets' quiescent curves,
                      powered equivalence (the family's checker, UH-20's, unedited; 2026-12-17)
  macro_rails.py      the output held while a rail is swept through it (nothing from ground); rails crossed by 3 V (2026-12-17)
  macro_equiv.py      the gated macros against the 2026-12-16 macros at nominal supply, within 2 mV (2026-12-17)
  no_programmable.py  no programmable part anywhere in the design (2026-12-16)
  opmargins --sweep   no ideal buffer, gain or switch in any built deck beyond the listed ones, each with its reason (2026-12-23)
  stages.py           every JFET stage amplifies at rest, over part x temperature, with its trimmer set (2026-12-23)
  q2rest.py           Q2's drain stays within .38 V of its setting: eight parts from 0 to 50 C, everything else that moves it, its bias follower's loop (2026-12-27)
  pairs.py            no pairing of the two J201 pairs moves the speaker's DC; halves inside the parts list's rule sound alike (2026-12-23)
  j201_bag.py         two J201s that read alike really are, with the meter's error in, and the guide's bag is large enough (2026-12-25)
  reg_draw            the regulators' draw is the netlist's own operating point (netlist.reg_draw(): positive, all three)
                      (2026-12-24: and it moves with the circuit: 10 mA more drawn from a rail must read as 10 mA more, the value
                      kept on disk must equal a fresh one, and the transformer deck must carry it)
  ledger_check.py     every ruled value in LEDGER.md that a build can show is in the build (2026-12-24)
    selftest.py        exit 1 if any check fails"""
import os, subprocess, sys
HERE = os.path.dirname(os.path.abspath(__file__)); PY = sys.executable
sys.path.insert(0, os.path.dirname(HERE))
bad = []
for s in ("models_check.py", "macro_supply.py", "macro_rails.py", "macro_equiv.py", "no_programmable.py"):
    r = subprocess.run([PY, os.path.join(HERE, s)], capture_output=True, text=True)
    last = [l for l in r.stdout.strip().splitlines() if l.strip()][-1:] or ["(no output)"]
    print(f"{s:20s} exit {r.returncode}  {last[0]}"); bad += [s] if r.returncode else []
r = subprocess.run([PY, os.path.join(HERE, "opmargins.py"), "--sweep"], capture_output=True, text=True)
print(f"{'opmargins --sweep':20s} exit {r.returncode}  {(r.stdout.strip().splitlines() or [r.stderr[-200:]])[-1]}"); bad += ["opmargins --sweep"] if r.returncode else []
r = subprocess.run([PY, os.path.join(HERE, "stages.py")], capture_output=True, text=True)
print(f"{'stages.py':20s} exit {r.returncode}  {(r.stdout.strip().splitlines() or [r.stderr[-200:]])[-1]}"); bad += ["stages.py"] if r.returncode else []
r = subprocess.run([PY, os.path.join(HERE, "q2rest.py")], capture_output=True, text=True)
print(f"{'q2rest.py':20s} exit {r.returncode}  {(r.stdout.strip().splitlines() or [r.stderr[-200:]])[-1]}"); bad += ["q2rest.py"] if r.returncode else []
r = subprocess.run([PY, os.path.join(HERE, "pairs.py")], capture_output=True, text=True)
print(f"{'pairs.py':20s} exit {r.returncode}  {(r.stdout.strip().splitlines() or [r.stderr[-200:]])[-1]}"); bad += ["pairs.py"] if r.returncode else []
r = subprocess.run([PY, os.path.join(HERE, "j201_bag.py")], capture_output=True, text=True)
print(f"{'j201_bag.py':20s} exit {r.returncode}  {(r.stdout.strip().splitlines() or [r.stderr[-200:]])[-1]}"); bad += ["j201_bag.py"] if r.returncode else []
r = subprocess.run([PY, os.path.join(HERE, "ledger_check.py")], capture_output=True, text=True)
print(f"{'ledger_check.py':20s} exit {r.returncode}  {(r.stdout.strip().splitlines() or [r.stderr[-200:]])[-1]}"); bad += ["ledger_check.py"] if r.returncode else []
import netlist as N, reg_draw_check
rd = N.reg_draw(); ok = all(v > 0 for v in rd.values())
print(f"{'reg_draw':20s} {'ok' if ok else 'FAIL'}  " + " ".join(f"{k} {v * 1e3:.3f} mA" for k, v in rd.items()) + f"  (sources {N.src_hash()})")
bad += [] if ok else ["reg_draw"]
ok, line = reg_draw_check.check(rd); print(f"{'reg_draw_check':20s} {'ok' if ok else 'FAIL'}  {line}"); bad += [] if ok else ["reg_draw_check"]
print("selftest:", "PASS" if not bad else "FAIL " + ", ".join(bad)); sys.exit(1 if bad else 0)
