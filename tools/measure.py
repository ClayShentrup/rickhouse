"""Measures for Rickhouse (SPDX-License-Identifier: AGPL-3.0-or-later), on top of the family's perceptual.py (read-only import
from the studio's amp-sanity folder)."""
import sys, os, numpy as np, paths
PERC = paths.suite_dir()
sys.path.insert(0, PERC)
import perceptual as PM

def pdl(y, ylin, sr=48000):
    return PM.pdl_db(PM.rnonlin(ylin, y, sr))

def edge_curve(render, x, levels_db, sr=48000, lin_db=-40.0):
    """render(x) -> heard output; pdl at each input level (x scaled), against the same level rendered lin_db down and scaled up"""
    out = []
    for L in levels_db:
        g = 10 ** (L / 20); y = render(g * x); yl = render(g * 10 ** (lin_db / 20) * x) * 10 ** (-lin_db / 20)
        out.append(pdl(y, yl, sr))
    return np.array(out)
