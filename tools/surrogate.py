"""A fast design model of the netlist (SPDX-License-Identifier: AGPL-3.0-or-later): the linear networks between the nonlinear
stages as filters taken from ngspice .ac, the stages as their ngspice DC transfer curves (hardware/verify/curves.py), the
LM3886 as its rail clip; Q2 as a circuit with its real drain load and source bypass (q2stage.py). No other coupling-cap bias shift
(except CJO's, after the J pair: jo_tau), no Sag, Shade off, reverb off. Used only to search part values quickly;
every number reported is re-measured on the full netlist in ngspice (tools/tran.py)."""
import os, sys, numpy as np
from scipy.signal import butter, sosfilt
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "hardware")); sys.path.insert(0, os.path.join(ROOT, "hardware", "verify"))
import design as D, curves as C, ac as AC

NODES = ["emf", "g1", "d1", "g2", "d2", "cp", "cw", "g4a", "d4b", "po"]

def _sval(v):
    m = {"f": 1e-15, "p": 1e-12, "n": 1e-9, "u": 1e-6, "m": 1e-3, "k": 1e3, "meg": 1e6, "g": 1e9}
    v = v.lower()
    for sfx in ("meg", "f", "p", "n", "u", "m", "k", "g"):
        if v.endswith(sfx) and not v.endswith("e" + sfx): return float(v[: -len(sfx)]) * m[sfx]
    return float(v)

def jo_tau(kn):
    """(2026-12-10) the time constant of CJO, the J pair's output coupling cap, into its divider: C x (Rd + Rdiv_t + the jo2 node's
    resistance to ground), read from the netlist at these knobs (the Clip step's input leg loads jo2). The DC curve ("j") is the
    stage's drain through the divider with CJO short, so the surrogate needs this high-pass after the curve: without it, the shift
    in the saturated pair's mean drain voltage during a hard note passed through at DC instead of charging CJO, and the slow lobe
    the cap releases when the note stops (SPICE: +0.31 V at cw 50 ms after the stop, decaying with ~0.45 s) was missing."""
    import netlist as N
    el = {}
    for l in N.build(kn).splitlines():
        f = l.split()
        if len(f) >= 4 and f[0][:1] in ("R", "C"): el[f[0]] = (f[1], f[2], _sval(f[3]))
    loads = [v for k, (a, b, v) in el.items() if k[0] == "R" and k != "RJT" and {a, b} == {"jo2", "0"}]
    assert el["CJO"][:2] == ("d3a", "jo1") and el["RJT"][:2] == ("jo1", "jo2") and "RJB" in el and loads
    return el["CJO"][2] * (el["RD3A"][2] + el["RJT"][2] + 1 / sum(1 / r for r in loads))

class Model:
    def __init__(self, kn, sr=48000, rail=26.2, os_=4):
        # (2026-12-10) the model runs at os_ x sr (run() upsamples its input and decimates its output): at 1x the stages' ultrasonic
        # content was missing, and with it part of the J pair's and the driver pair's rectified slow content (work/clipprop/core.py)
        self.kn = D.knobs(kn); self.sr_io = sr; self.sr = sr * os_; self.rail = rail
        f, r = AC.response(dict(self.kn, shade=0, reverb=0), NODES[1:], f0=5, f1=self.sr / 2, ppd=48)
        self.f = f; self.H = {n: r[n] for n in NODES[1:]}   # (complex, straight from ngspice: until 2026-12-09 its phase, in radians, was read here as degrees, so every filter was ~zero-phase)
        self.H["emf"] = np.ones_like(f, complex)
        self.cv = {}
        for nm, fn in (("q1", C.q1), ("j", C.clipj), ("drv", lambda: C.drv(rail=rail))):
            x, y = fn(); i0 = np.argmin(abs(x)); self.cv[nm] = (x, y - y[i0])
        self.q2t = C.q2_table()                                  # (2026-12-10) Q2 as a circuit: q2stage.py
        # Clip (2026-12-08) is the stepped pad / share stage (work/clipprop/core.py models it); this fast model covers Clip 0 only
        if self.kn.get("clip", 0.0) > 0: raise NotImplementedError("the fast model covers Clip 0 only; the stepped Clip is in the netlist")
        self.c = 0.0

    # The DC curves are the stages unloaded (curves.py); the AC run has the real load on each drain. So a filter that starts at a drain
    # starts from the stage's unloaded output, H[gate] x the curve's small-signal slope: the AC data then supplies the load at every
    # frequency (the stage as a nonlinear drain current into Rd || the load). Before 2026-12-08 the filters divided by the loaded
    # drain, which dropped each stage's loading (Q2 +7.4 dB, the driver +2.1, the J pair +0.9, Q1 +0.6 at the hold set's contexts).
    # (2026-12-10) Q2 is no longer a curve: q2stage solves its loaded drain, so a filter from d2 is the plain ratio from H(d2).
    UNLOADED = {"d1": ("g1", "q1"), "d4b": ("g4a", "drv")}

    def _q2(self, g2):
        """Q2's loaded drain, as the deviation from idle (V), for its gate voltage g2 (tools/q2stage.py)"""
        import q2stage as Q2S
        ld = self.__dict__.get("_q2load") or self.__dict__.setdefault("_q2load", Q2S.load(self.kn))
        d0 = self.__dict__.get("_q2idle") or self.__dict__.setdefault("_q2idle", Q2S.idle(self.q2t))
        return Q2S.run(g2, self.q2t, ld, self.sr) - d0

    def _slope(self, nm):
        x, y = self.cv[nm]; i = np.argmin(abs(x)); return (y[i + 1] - y[i - 1]) / (x[i + 1] - x[i - 1])

    def _hsrc(self, a):
        if a in self.UNLOADED: g, nm = self.UNLOADED[a]; return self.H[g] * self._slope(nm)
        return self.H[a]

    def _lamj(self):
        """the J pair's load (1 uF into its output divider: flat in band) as a factor on its unloaded curve, at 1 kHz"""
        k = int(np.argmin(abs(self.f - 1000.0))); return float(abs(self.H["cw"][k] / self.H["cp"][k]) / abs(self._slope("j")))

    def _hpj(self, y):
        """CJO's high-pass on the J pair's curve output (see jo_tau); first order, causal, from rest (the curves are idle-referenced)"""
        from scipy.signal import bilinear, lfilter
        tau = self.__dict__.get("_tauj") or self.__dict__.setdefault("_tauj", jo_tau(self.kn))
        b, a = bilinear([tau, 0.0], [tau, 1.0], fs=self.sr); return lfilter(b, a, np.asarray(y, float))

    def _filt(self, x, a, b):
        # (2026-12-10) 4 s of padding (was 1 s): with the responses now down to 0.05 Hz, the slowest coupling poles' tails must not wrap
        H = self.H[b] / self._hsrc(a); n = len(x); N = 1 << int(np.ceil(np.log2(n + 4 * self.sr)))
        fr = np.fft.rfftfreq(N, 1 / self.sr)
        mag = np.interp(fr, self.f, np.abs(H)); ph = np.interp(fr, self.f, np.unwrap(np.angle(H)))
        mag[fr < self.f[0]] = 0
        return np.fft.irfft(np.fft.rfft(x, N) * mag * np.exp(1j * ph), N)[:n]

    def _curve(self, nm, x):
        """the stage's DC curve, interpolated shape-preserving (PCHIP: monotone wherever the data is, no overshoot at knees).
        Piecewise-linear interpolation put a kink at every grid step, and a padded signal spanning a few steps picked up harmonics
        the stage does not make (2026-12-08, the SPICE check at Clip 10, clean contexts); a plain cubic spline can overshoot at
        knees and make them again."""
        sp = self.__dict__.setdefault("_spl", {})
        if nm not in sp:
            from scipy.interpolate import PchipInterpolator
            cx, cy = self.cv[nm]; sp[nm] = (PchipInterpolator(cx, cy, extrapolate=False), cx[0], cx[-1])
        f, lo, hi = sp[nm]; return f(np.clip(x, lo, hi))

    JOS = 4   # (2026-12-10) the J pair's curve runs at 4x: it switches rail to rail, and at 1x its harmonics alias into the audio and
              # sub-audio bands (SPICE's own gja through the curve: d3b off by 0.48 V rms at 1x, 0.010 V at 4x; 20-40 Hz content 2.1x
              # SPICE's at 1x, equal at 4x)
    def _jcurve(self, x):
        from scipy.signal import resample_poly
        k = max(1, int(round(self.JOS * 48000 / self.sr)))         # (a model already running at 4x needs none)
        if k == 1: return self._curve("j", x)
        n = len(x); return resample_poly(self._curve("j", resample_poly(np.asarray(x, float), k, 1)), 1, k)[:n]

    def run(self, emf, out="po", clip=None):
        from scipy.signal import resample_poly
        k = self.sr // self.sr_io; e = np.asarray(emf, float)
        if k == 1: return self._run(e, out, clip)
        return resample_poly(self._run(resample_poly(e, k, 1), out, clip), 1, k)[: len(e)]

    def _run(self, emf, out="po", clip=None):
        c = self.c if clip is None else clip
        x = self._filt(emf, "emf", "g1"); y = self._curve("q1", x)
        x = self._filt(y, "d1", "g2"); y = self._q2(x)
        x = self._filt(y, "d2", "cp")
        y = self._hpj(self._jcurve(x) * self._lamj())
        if out == "cw": return y
        x = self._filt(y, "cw", "g4a"); y = self._curve("drv", x)
        y = self._filt(y, "d4b", "po")
        lim = self.rail - 2.0   # the LM3886's swing (data sheet dropout ~1.6/2.5 V at 100 mA, more at amps)
        return lim * np.tanh(y / lim) if out == "po_soft" else np.clip(y, -lim, lim)

def cab_placeholder(y, sr=48000):
    """a stand-in for the cab (2nd-order 90 Hz high-pass, 2nd-order 5 kHz low-pass, 4th-order 8 kHz low-pass) for design
    measures only, until the TONEX-fitted cab exists"""
    for s in (butter(2, 90, "hp", fs=sr, output="sos"), butter(2, 5000, "lp", fs=sr, output="sos"), butter(4, 8000, "lp", fs=sr, output="sos")):
        y = sosfilt(s, y)
    return y
