"""What real playing asks of the speaker and the chip at worst (SPDX-License-Identifier: AGPL-3.0-or-later), 2026-12-24: 132 V, every knob at 10 (Clip, Shade and Reverb 0).
Two steps, because the preamp runs from regulated rails and does not see Sag: the whole amp gives the chip's + input once (stiff supply), then cleanpower.py's bench (chip, output network, load,
transformer, bridge, reservoirs, Sag) plays it at any Sag.
  redrocks   the loudest 2 s of the dry DI at its recorded level
  chord      an A power chord held without decay at the level of the loudest 0.1 s of Red Rocks: what a player can hold for minutes with a sustainer or feeding back. Repeats every 1/55 s.
The steady sines of cleanpower.py are the safety bound; these are what a rating is judged on.
    playpower.py rec | run [--sags '[0.2, 0.5, 1]'] [--loads '[null]']      -> work/playpower_in.npz, work/playpower.json"""
import json, os, sys, tempfile, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(HERE)); sys.path[:0] = [os.path.join(ROOT, "tools"), HERE, os.path.dirname(HERE)]
import tran, slot, di, di_frames as F, cleanpower as C
IN = os.path.join(ROOT, "work", "playpower_in.npz"); KN = dict(gain=10, treble=10, bass=10, master=10, clip=0, shade=0, reverb=0, sag=0); SR = F.SR; T0 = 0.3; LEAD = 15137; TR = 2.0; TC = 0.6
def loud(d, secs):
    x = di.load_di(F.paths.di_file(F.DIS[d])); n = int(secs * SR); e = np.convolve(x ** 2, np.ones(4800) / 4800, "same"); c = np.cumsum(np.r_[0, e]); k = int(np.argmax(c[n:] - c[:-n])); s = x[k:k + n] * F.FS; s[:480] *= np.linspace(0, 1, min(480, n)); return s
def rec():
    r = loud("redrocks", TR); t = np.arange(int(TC * SR)) / SR; ch = sum(np.sin(2 * np.pi * f * t + p) for f, p in ((110, 0), (165, 1), (220, 2))); ch *= np.sqrt(np.mean(loud("redrocks", 0.1) ** 2) / np.mean(ch ** 2)); ch[:480] *= np.linspace(0, 1, 480)
    x = np.r_[np.zeros(int(T0 * SR)), r, np.zeros(int(0.1 * SR)), ch]
    with slot.spice_slot(2): o = tran.run_segment(x, KN, probes=("pinp", "po"), supply="dc", source="jack", tag="plr", os_rate=2)
    np.savez(IN, x=x, pinp=o["pinp"], po=o["po"], stamp=o["_stamp"]); print(f"kept {IN}: {o['_secs']:.0f} s   {o['_stamp']}")
def run(sags, loads):
    z = np.load(IN); y = z["pinp"].astype(float); a = int(T0 * SR); n = int(TR * SR); e = int((T0 + TR + 0.1 + TC) * SR) - 480; q = 22 * SR // 55; base = y[e - q:e].copy(); x = 480; g = np.linspace(0, 1, x); base[-x:] = base[-x:] * (1 - g) + y[e - q - x:e - q] * g   # 0.4 s, 22 repeats of 1/55 s, the seam faded over 10 ms
    sig = dict(redrocks=np.r_[np.zeros(int(0.3 * SR)), y[a:a + n]], chord=np.r_[np.zeros(LEAD), np.tile(base, 5)]); res = []
    for nm, w in sig.items(): i = LEAD if nm == "chord" else int(0.3 * SR); w[i:i + 4800] *= np.sin(np.linspace(0, np.pi / 2, 4800)) ** 2
    print(f"input: {z['stamp']}")
    for load in loads:
        for nm, w in sig.items():
            for sag in sags:
                o = C.play(w, SR, 1.1, sag, load, 0.35 if nm == "redrocks" else 0.9); o.update(signal=nm, sag=sag, load=load); res.append(o)
                print(f"  {'speaker' if load is None else f'{load} ohm':8s} {nm:9s} Sag {sag:4g}: load {o['load_w']:.1f} W, voice coil {o['coil_w']:.1f} W; {o['i_rms']:.2f} A rms, {o['i_pk']:.1f} A peak; chip {o['chip_w']:.1f} W; Sag rheostat {o['rheo_a']:.2f} A rms", flush=True)
    json.dump(res, open(os.path.join(ROOT, "work", "playpower.json"), "w"), indent=1)
if __name__ == "__main__":
    arg = lambda n, d: json.loads(sys.argv[sys.argv.index(n) + 1]) if n in sys.argv else d
    rec() if sys.argv[1] == "rec" else run(arg("--sags", [0, 0.2, 0.5, 1, 3, 10]), arg("--loads", [None]))
