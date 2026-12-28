"""Where the untracked inputs live on this machine (SPDX-License-Identifier: AGPL-3.0-or-later): the dry DI recordings (RH_DI_DIR) and
the family's measurement suite (RH_SUITE_DIR). Set the environment variables, or put {"di_dir": ..., "suite_dir": ...} in
work/local.json (never tracked)."""
import os, json
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); _C = os.path.join(ROOT, "work", "local.json")
def _get(env, key):
    v = os.environ.get(env) or (json.load(open(_C)).get(key) if os.path.exists(_C) else None)
    if not v: raise SystemExit(f"set {env}, or {key!r} in work/local.json")
    return os.path.expanduser(v)
def suite_dir(): return _get("RH_SUITE_DIR", "suite_dir")
def di_file(name): return os.path.join(_get("RH_DI_DIR", "di_dir"), name)
PUZZLE = "the-puzzle-remains-lead.wav"
