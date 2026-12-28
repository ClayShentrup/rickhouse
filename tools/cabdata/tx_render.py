"""Host IK TONEX headlessly (Spotify pedalboard; the installed VST3 loaded in place, nothing installed or copied) and render a
signal through a library preset (SPDX-License-Identifier: AGPL-3.0-or-later). TONEX keeps the selected preset in its component
state as the same JUCE-base64 string a .txp preset file holds: take any saved TONEX state that has a preset loaded (TONEX_BASE:
a REAPER vst_chunk, base64), swap that string for the wanted .txp's, fix the component size, wrap it as pedalboard's raw_state.
    TONEX_BASE=chunk.b64 TONEX_LIBRARY=<its Library/Presets folder> python tx_render.py "PRESET NAME" in.wav out.wav"""
import sys, os, base64, struct, numpy as np, soundfile as sf, pedalboard
import juceb64
LIB = os.environ.get("TONEX_LIBRARY", "")   # TONEX's own Library/Presets folder
VST3 = "/Library/Audio/Plug-Ins/VST3/TONEX.vst3"
def chunk_for(preset):
    r = base64.b64decode(open(os.environ["TONEX_BASE"]).read()); i = r.find(b"29832."); j = r.find(b"\x00", i)
    new = open(os.path.join(LIB, preset + ".txp"), "rb").read().strip()
    out = r[:i] + new + r[j:]; n = struct.unpack("<I", out[:4])[0] + (len(new) - (j - i))
    return struct.pack("<I", n) + out[4:]
def state_for(preset):
    r = chunk_for(preset); n = struct.unpack("<I", r[:4])[0]
    comp = r[8:8 + n]
    xml = b'<?xml version="1.0" encoding="UTF-8"?> <VST3PluginState><IComponent>' + juceb64.enc(comp).encode() + b'</IComponent></VST3PluginState>'
    return b"VC2!" + struct.pack("<I", len(xml)) + xml + b"\x00"
def render(preset, x, sr):
    pl = pedalboard.load_plugin(VST3)
    pl.raw_state = state_for(preset)
    pl.reset()
    # settle: a second of silence first
    z = np.concatenate([np.zeros(sr), x]).astype(np.float32)
    y = pl.process(z[None, :], sr, buffer_size=512)
    return y[:, sr:]
if __name__ == "__main__":
    preset, di, out = sys.argv[1], sys.argv[2], sys.argv[3]
    x, sr = sf.read(di); x = x if x.ndim == 1 else x.mean(1)
    y = render(preset, x, sr)
    sf.write(out, y.T.astype(np.float32), sr, subtype="FLOAT")
    print(preset, y.shape, "peak", float(np.abs(y).max()), "rms", float(np.sqrt(np.mean(y**2))))
