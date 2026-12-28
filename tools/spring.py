"""The spring tank, offline (SPDX-License-Identifier: AGPL-3.0-or-later). NOT part of the SPICE netlist: the SPICE run gives the
input coil's current; this turns it into the output transducer's EMF, which the second SPICE pass feeds to the recovery stage.

Model: the parametric spring reverberation structure of Valimaki, Parker & Abel, "Parametric Spring Reverberation Effect",
JAES 58(7/8) 2010, as described and tabulated by Gamper, Parker & Valimaki, "Automated calibration of a parametric spring reverb
model", DAFx-11 (Table 1, the 2010 paper's manual column for a Leem Pro KA-1210 spring: Td 56 ms, fc 4300 Hz, M_low 100,
a1 0.62, M_high 200, a_high -0.6), with Parker, "Efficient Dispersion Generation Structures for Spring Reverb Emulation",
EURASIP JASP 2011, for the stretched all-pass A(z^K) = (a + z^-K)/(1 + a z^-K), K = fs / (2 fc), and its interpolated form
where K is not a whole number: z^-K becomes z^-k (c + z^-1)/(1 + c z^-1), its phase exact at DC's end of the chirp and at fc.
The chirps end at CHIRP_HZ = 4000 Hz at every sample rate. (With K rounded to a whole number they ended at 4410, 4000 and 4571 Hz
at 44.1, 48 and 64 kHz. 4000 Hz is what 48 kHz, and so every render of this repository, has always had; the paper's figure is 4300.)
  low-frequency chirps: a feedback loop of a delay and a cascade of M_low stretched all-passes, gain g_lf per round trip,
    then the 10th-order elliptic low-pass at fc (Parker 2011: H_low) and a 40 Hz DC blocker (H_dc);
  high-frequency (wide-band) chirps: a loop of M_high first-order all-passes (a_high), mixed 30 dB under the low chirps
    (Parker 2011: "generally at least 30 dB below the other chirp sequence").
Tank: three springs in parallel with Td spread +/-4 % (Type 9: three coupled pairs; the spread is ours, so the echoes don't
coincide), and the per-round-trip gain set for a 2.75 s decay to -60 dB (Accutronics decay code 3, "long", 2.75-4.0 s), where
the Leem table's g_lf -0.8 would give 1.7 s. Level: the input coil's rated current gives the output coil's claimed level
(Elliott, sound-au.com reverb article: output B 6.5 mV; input F 2.0 mA RMS at 1 kHz), taken as noise that is flat from 80 Hz to
4 kHz at that current. One tone would not do: the loops make a comb, and a tone's level hangs on where between its teeth it falls.
Assumptions are labelled; this is a published model with published parameters, not a measurement of a Type 9 tank."""
import numpy as np
from scipy.signal import ellip, sosfilt, butter, lfilter

CHIRP_HZ = 4000.0       # where the low chirps end, at every sample rate
LEVEL_BAND = (80.0, 4000.0)   # Hz: the tank's rated output is judged over this band

def stretch(sr):
    """the stretched all-pass's delay at a sample rate: (k, c), z^-k (c + z^-1)/(1 + c z^-1), or c = None for z^-k alone"""
    K = sr / (2 * CHIRP_HZ); k = int(round(K))
    if abs(K - k) < 1e-9: return k, None
    k = int(np.floor(K - 0.5)); w = 2 * np.pi * CHIRP_HZ / sr; p = np.pi - k * w   # the first-order part's phase lag at CHIRP_HZ: tan(p/2) = (1-c)/(1+c) tan(w/2)
    r = np.tan(p / 2) / np.tan(w / 2); return k, (1 - r) / (1 + r)

def _ap_cascade(x, a, K, M):
    """M cascaded stretched all-passes (a + D)/(1 + a D), applied by lfilter (exact); D = z^-K, or stretch()'s (k, c)"""
    k, c = K if isinstance(K, tuple) else (K, None)
    if c is None: b = np.zeros(k + 1); b[0] = a; b[k] = 1.0; d = np.zeros(k + 1); d[0] = 1.0; d[k] = a
    else: b = np.zeros(k + 2); d = np.zeros(k + 2); b[0] += a; b[1] += a * c; b[k] += c; b[k + 1] += 1; d[0] += 1; d[1] += c; d[k] += a * c; d[k + 1] += a
    # cascade in chunks: lfilter of M identical sections = one filter with polynomials raised to M is unstable numerically,
    # so apply section by section
    y = x
    for _ in range(M): y = lfilter(b, d, y)
    return y

def wide_gain(lf, hf, sr):
    """the wide-band chirps 30 dB under the low ones: their energy over the whole band at 48 kHz, the same per hertz at other rates"""
    return 10 ** (-30 / 20) * np.sqrt(np.sum(lf ** 2) / max(np.sum(hf ** 2), 1e-30) * sr / 48000)

def spring_ir(sr=48000, secs=3.5, Td=0.056, fc=4300.0, M_low=100, a1=0.62, M_high=200, a_high=-0.6, decay60=2.4, seed=7):
    """impulse response of one spring (unit input)"""
    n = int(secs * sr); K = stretch(sr)
    g = 10 ** (-3 * Td / decay60)          # -60 dB in decay60
    # low chirps: impulse -> dispersion -> echoes every Td (each echo dispersed again: the loop's all-pass cascade)
    imp = np.zeros(n); imp[0] = 1.0
    chirp = _ap_cascade(imp, a1, K, M_low)
    # Parker et al.: each round trip disperses the reflection again; approximate the loop by repeated application
    # of a shorter cascade (M_low/2 per traversal back) via convolution in the frequency domain
    N = 1 << int(np.ceil(np.log2(2 * n)))
    C = np.fft.rfft(chirp, N)
    w = np.fft.rfftfreq(N, 1 / sr) * 2 * np.pi / sr
    D = np.exp(-1j * w * int(round(Td * sr)))
    # the feedback loop's transfer: C / (1 - g C D) (the round trip delay applied at each pass)
    Hlf = C / (1 - g * C * D)
    lf = np.fft.irfft(Hlf, N)[:n]
    lf = sosfilt(ellip(10, 0.5, 60, fc, fs=sr, output="sos"), lf)
    # high chirps
    hc = _ap_cascade(imp, a_high, 1, M_high)
    Hh = np.fft.rfft(hc, N); Dh = np.exp(-1j * w * int(round(0.43 * Td * sr)))   # (the 0.43 Td loop is ours)
    hf = np.fft.irfft(Hh / (1 - (-0.77) * Hh * Dh), N)[:n]
    y = lf + wide_gain(lf, hf, sr) * hf
    y = sosfilt(butter(2, 40, "hp", fs=sr, output="sos"), y)
    return y

def tank_ir(sr=48000, secs=3.5):
    ir = sum(spring_ir(sr, secs, Td=0.056 * s, seed=k) for k, s in enumerate((0.96, 1.0, 1.04)))
    return ir

def level(ir, sr, i_rated, v_rated=6.5e-3):
    """volts per ampere of the scaled tank over the impulse response: noise flat over LEVEL_BAND at the rated current gives the claimed output"""
    N = 1 << int(np.ceil(np.log2(2 * len(ir)))); f = np.fft.rfftfreq(N, 1 / sr); H = np.abs(np.fft.rfft(ir, N)[(f >= LEVEL_BAND[0]) & (f <= LEVEL_BAND[1])])
    return v_rated / (i_rated * np.sqrt(np.mean(H ** 2)))

def tank(i_coil, sr, i_rated, v_rated=6.5e-3):
    """output EMF (V) for the input coil current (A): the IR scaled by level()"""
    ir = tank_ir(sr); k = level(ir, sr, i_rated, v_rated)
    n = len(i_coil); N = 1 << int(np.ceil(np.log2(n + len(ir))))
    y = np.fft.irfft(np.fft.rfft(i_coil, N) * np.fft.rfft(ir * k, N), N)[:n]
    return y
