from law import *
os.environ["CLI"] = O + os.environ.get("CLIV", "cliv"); sys.path.insert(0, H + "rickhouse-eng-work/clipstudy"); import lib as L
KN = dict(treble=6, bass=4, shade=5, sag=3); _z = {}
def out(gm, dk, x=None): return ren(L.X if x is None else x, dk, gm, tap=None, **KN)
def base(gm):
    if gm not in _z: y0 = out(gm, pos(0)); L._c[(gm, "lin")] = out(gm, pos(0), L.X * L.A) / L.A; _z[gm] = y0, L.pdl(gm, y0), L.lu(y0)
    return _z[gm]
def hold(gm, dk):
    y0, p0, l0 = base(gm); y = out(gm, dk); q = L.pdl(gm, y) - p0; return y, q, L.lu(y) - l0, float(L.R(y0, y).mean())
SX = np.r_[DI["redrocks"][:int(1.0 * SR)], DI["redrocks"][int(8.0 * SR):int(9.4 * SR)]]
def scan(a, b): return step(a, b, W80)[0], step(a, b, W18)[0]
