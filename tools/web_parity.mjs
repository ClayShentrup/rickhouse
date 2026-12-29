// The browser's engine (WebAssembly) against the native renderer, sample for sample, and the page's defaults and presets against the plug-in's.
//   node tools/web_parity.mjs [--cli build/rickhouse_cli] [--wasm docs/play/rickhouse.wasm] [--in guitar.f32] [--rate 48000] [--limit -120] [--bench]
// --in: mono 32-bit float; without it, plucked notes and chords made here, so no recording is needed. Settings: web/parity.json, and one run with knobs
// turned while playing. FAIL if any sample differs by more than --limit dB re the output's peak. Both sides are built without fused multiply-adds, so
// what is left is their math libraries' last bits.  SPDX-License-Identifier: AGPL-3.0-or-later
import { readFileSync, writeFileSync, mkdtempSync, rmSync } from 'node:fs';
import { execFileSync } from 'node:child_process';
import { tmpdir } from 'node:os';
import { join, dirname } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';
const root = join(dirname(fileURLToPath(import.meta.url)), '..'), arg = (k, d) => { const i = process.argv.indexOf(k); return i > 0 ? process.argv[i + 1] : d; };
const cli = arg('--cli', join(root, 'build/rickhouse_cli')), sr = Number(arg('--rate', '48000')), limit = Number(arg('--limit', '-120')), bench = process.argv.includes('--bench');
const { amp } = await import(pathToFileURL(join(root, 'docs/play/amp.js'))), { loadAmp } = await import(pathToFileURL(join(root, 'docs/play/player/wasm-amp.js')));
const engine = await loadAmp(readFileSync(arg('--wasm', join(root, 'docs/play/rickhouse.wasm')))), plan = JSON.parse(readFileSync(join(root, 'web/parity.json'), 'utf8'));
let failed = 0; const check = (ok, msg) => { if (!ok) failed++; console.log(`${ok ? 'PASS' : 'FAIL'} ${msg}`); }, byKey = Object.fromEntries(amp.params.map((p, i) => [p.key, i]));

{   // the page against the plug-in
  const src = readFileSync(join(root, 'source/PluginProcessor.cpp'), 'utf8'), defs = {}; let bad = 0;
  for (const m of src.matchAll(/knob\("(\w+)",\s*"[^"]*",\s*([-\d.]+)f\)/g)) defs[m[1]] = Number(m[2]);
  for (const m of src.matchAll(/AudioParameterInt>\(ParameterID\{"(\w+)", 1\}, "[^"]*", \d+, [^,]+, (\d+)\)/g)) defs[m[1]] = Number(m[2]);
  for (const m of src.matchAll(/AudioParameterChoice>\(ParameterID\{"(\w+)", 1\}, "[^"]*", StringArray\{[^}]*\}, (\d+)\)/g)) defs[m[1]] = Number(m[2]);
  for (const [k, v] of Object.entries(defs)) if (!(k in byKey) || amp.params[byKey[k]].def !== v) { bad++; console.log(`  ${k}: ${k in byKey ? amp.params[byKey[k]].def : 'missing'} on the page, ${v} in the plug-in`); }
  check(!bad && Object.keys(defs).length === 9, `defaults: ${Object.keys(defs).length} of the plug-in's 9 parameters read, ${bad} different on the page`);
  const native = JSON.parse(execFileSync(cli, ['--presets']).toString()), same = JSON.stringify(native.map(p => [p.name, p.knobs])) === JSON.stringify(amp.presets.map(p => [p.name, p.values]));
  check(same, `presets: ${native.length} in the plug-in, ${amp.presets.length} on the page, ${same ? 'the same' : 'DIFFERENT'}`);
  check(sr !== 48000 || engine.create(sr).latency() === 12, `the converters' delay is reported: ${engine.create(sr).latency()} samples`);
}

let x; if (arg('--in')) { const b = readFileSync(arg('--in')); x = new Float32Array(b.buffer.slice(b.byteOffset, b.byteOffset + b.byteLength)); } else {
  x = new Float32Array(Math.round(3 * sr)); const notes = [[0, 82.41, .5], [.4, 196, .3], [.4, 246.94, .3], [.4, 329.63, .25], [1.1, 659.26, .4], [1.6, 110, .6], [1.6, 164.81, .5], [2.2, 440, .05]];   // [s, Hz, level]
  for (const [t0, f, a] of notes) for (let i = Math.round(t0 * sr); i < x.length; i++) { const t = i / sr - t0; let s = 0; for (let h = 1; h <= 8 && h * f < sr / 2.5; h++) s += Math.sin(2 * Math.PI * h * f * t) * Math.exp(-(1.5 + h) * t) / h; x[i] += a * 0.5 * s * Math.min(1, t / 0.002); }
}
const B = 128, tmp = mkdtempSync(join(tmpdir(), 'rickhouse-parity-')), inF = join(tmp, 'in.f32'), outF = join(tmp, 'out.f32'); writeFileSync(inF, Buffer.from(x.buffer)); let worst = -Infinity, checked = 0;
const runs = [...plan.settings.map(s => ({ ...s, moves: [] })), { name: plan.moves.name, knobs: {}, moves: plan.moves.at.map((t, i) => [Math.ceil(t * sr / B) * B, plan.moves.values[i]]) }];
try {
  for (const s of runs) {
    for (const k of [...Object.keys(s.knobs), ...s.moves.flatMap(m => Object.keys(m[1]))]) if (!(k in byKey)) throw new Error(`web/parity.json: no parameter ${k}`);
    const moves = s.moves;
    const vals = Object.fromEntries(amp.params.map(p => [p.key, p.def])); Object.assign(vals, s.knobs);
    execFileSync(cli, [inF, outF, String(sr), `block=${B}`, ...amp.params.map(p => `${p.cli}=${vals[p.key]}`), ...moves.flatMap(([i, v]) => Object.entries(v).map(([k, q]) => `${k}@${i / sr}=${q}`))], { stdio: ['ignore', 'ignore', 'ignore'] });
    const b = readFileSync(outF), nat = new Float32Array(b.buffer.slice(b.byteOffset, b.byteOffset + b.byteLength));
    const a = engine.create(sr); amp.params.forEach((p, id) => a.setParam(id, vals[p.key])); a.prepare();
    const y = new Float32Array(x.length), l = new Float32Array(B), r = new Float32Array(B), inb = new Float32Array(B); let sides = 0; const t0 = performance.now();
    for (let i = 0; i < x.length; i += B) {
      for (const [at, v] of moves) if (at === i) for (const [k, q] of Object.entries(v)) a.setParam(byKey[k], q);
      const n = Math.min(B, x.length - i); inb.fill(0); inb.set(x.subarray(i, i + n)); a.process(inb, l, r, n); y.set(l.subarray(0, n), i); for (let j = 0; j < n; j++) if (l[j] !== r[j]) sides++;
    }
    const secs = (performance.now() - t0) / 1000; a.destroy(); let peak = 0, d = 0; for (let i = 0; i < y.length; i++) { peak = Math.max(peak, Math.abs(nat[i])); d = Math.max(d, Math.abs(nat[i] - y[i])); if (!(y[i] === y[i])) d = Infinity; }
    const rel = d === 0 ? -Infinity : 20 * Math.log10(d / peak); worst = Math.max(worst, rel); checked++;
    check(nat.length === x.length && peak > 1e-3 && rel <= limit && !sides, `${s.name.padEnd(34)} peak ${(20 * Math.log10(peak)).toFixed(1)} dBFS, largest difference ${d === 0 ? 'none' : rel.toFixed(1) + ' dB re peak'}${bench ? `, ${(100 * secs * sr / x.length).toFixed(1)} % of the time` : ''}`);
  }
} finally { rmSync(tmp, { recursive: true, force: true }); }
console.log(`web_parity: ${failed} failed; ${checked} renders, worst ${worst === -Infinity ? 'bit-identical' : worst.toFixed(1) + ' dB re peak'} (limit ${limit})`); process.exit(failed ? 1 : 0);
