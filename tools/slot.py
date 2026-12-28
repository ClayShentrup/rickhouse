"""At most N ngspice runs from this tree at once (file locks in work/.slots; SPDX-License-Identifier: AGPL-3.0-or-later)."""
import contextlib, fcntl, os, time
DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "work", ".slots")
@contextlib.contextmanager
def spice_slot(n=2):
    os.makedirs(DIR, exist_ok=True); fh = None
    while fh is None:
        for k in range(n):
            f = open(os.path.join(DIR, str(k)), "w")
            try: fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB); fh = f; break
            except OSError: f.close()
        else: time.sleep(0.05)
    try: yield
    finally: fh.close()
