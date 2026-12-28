# Amp engine optimization notes (from the Hanwell pass, 2026-11-27/28)

Written by the Hanwell side for the UH-20 and Rindu sides. Kept up to date as the Hanwell work goes on.
Hanwell branch: `optimize` in the Hanwell repo (pushed): b4907b0 reference set, 98f7c11 engine (exact rewrites + base-rate cab),
8cf9a65 coefficient tables + OS by host rate, cbdc4bb wasm rebuild + time-aligned residual.
Status (2026-11-28, after the cab revert, commit 334729a): all gates green locally (reference check 0 FAIL, worst band 0.055 dB, loudness 0.003 LU, aliasing unchanged;
amp_sanity 89 checks 0 FAIL; ctest + ASan/UBSan; WASM parity -125 dB). Waiting on the owner's blind A/B.

## 1. Reference set and checker (do this first, with the untouched engine)

- `reference_check.py` (copy here, the master copy is tools/reference_check.py in the Hanwell repo). It is Hanwell-specific in
  four places you must adapt: `DEFAULTS` (plug-in defaults, every knob named on each render), `SETTINGS` (clean, edge,
  crunch, gain 10, clip 5/10, master 10 + sag, echo/reverb, the presets), `DIS` (DI excerpts) and the sanity spec path
  (`tests/sanity/<amp>.json`). It imports the repo's vendored `tools/amp_sanity.py`.
- Committed set (`tests/reference/`): the four published DIs as 20 s **16-bit FLAC** excerpts (2.1 MB total; 24-bit was
  5.5 MB) + `reference.json` (52 KB) of measured features. No waveforms are committed: residuals come from a reference
  CLI built from the same source with `-DHW_REFERENCE=1` (CMake target `hanwell_cli_ref`).
  Excerpt starts used: puzzle lead 18 s, Shape rhythm 0 s, Shape chorus lead 16 s, Red Rocks 10 s.
- Also: the tests' Karplus plucks re-generated in Python sample-for-sample (same LCG), and amp_sanity's `guitar_di()`.
- Tolerances (the owner's): third-octave bands **50 Hz-20 kHz** within ±0.5 dB per channel (was 8 kHz until 2026-11-28: see
  the base-rate cab below, which passed to 8 kHz, was ~1 dB bright at 16-20 kHz, and the owner heard it in the blind A/B); integrated loudness within 0.2 LU;
  aliasing on 880/1318 Hz tones at amp_sanity's hot corners within its -50 dB limit ('all gain 10' exempt, as in
  amp_sanity) and no more than 3 dB above the reference; amp_sanity touch + sweep 0 FAIL. Residual: information only.
- `--write --cli <ref cli>` renders the set; `--cli <ref cli> --tight` proves the reference build still reproduces it
  (CI); `--cli build/x_cli --ref-cli build/x_cli_ref --quick` is the gate.
- Keep old goldens as `tests/golden/reference/` and build the test binary a second time with `-DHW_REFERENCE=1`
  (`hanwell_tests_reference`) checking those: the reference engine then provably stays buildable (-152 dB).
  Note `.gitignore` `*.f32` needs a `!tests/golden/reference/*.f32` exception.

### Aliasing measure: amp_sanity's alone is NOT safe for comparing oversampling factors
amp_sanity's measure masks ±250 Hz around each harmonic. At some oversampling ratios the aliases land inside those
masks: for Hanwell, 5x and 7x *looked* better than 8x (e.g. gain 10: -60 dB at 5x vs -53 at 8x) while really being
worse. reference_check therefore also uses an exact measure: a 1 s rectangular window on the integer-Hz tone puts every
harmonic and every alias exactly on a bin, so off-harmonic bins are aliasing, nothing hides. Real numbers (Hanwell,
gain=10 corner, worst of 880/1318): 4x -38.0, 5x -42.2, 6x -45.7, 7x -49.4, 8x -53.0 dB. Gate on both measures.

## 2. Profiling headless on this Mac (works; `sample` stalls)

- Build a profiling variant with `-DHW_PROFILE=1`: RAII scopes `HW_PROF(STAGE)` around each stage that read the ARM
  virtual counter directly: `asm volatile("isb\n mrs %0, cntvct_el0" : "=r"(v))` (24 MHz; frequency from
  `cntfrq_el0`). Calibrate the empty-scope cost (about 8.5 ns per call) and subtract it per call. Quantisation averages
  out over millions of calls. Macros compile to nothing in normal builds (verify bit-identity vs the old CLI).
- Absolute numbers inflate (isb serialises), so use it for the breakdown only; measure real CPU with a separate
  unprofiled bench: best of 5 passes over a 20 s DI in 128-sample blocks (`tools/hanwell_bench.cpp`).
- Run benches WITHOUT nice: nice'd threads land on efficiency cores and read ~2x slow. They are short and
  single-threaded. Run heavy render batches at nice 10.
- zsh does not word-split `$a`: use `${=a}` when passing "k=v k=v" strings.
- WASM CPU in Node: `tools/web_bench.mjs` (best of 3, 128-sample blocks).
- Check whether you are latency- or throughput-bound: run two engines interleaved sample by sample in one thread. For
  Hanwell it was no faster than sequential -> throughput-bound -> only reducing work helps (reordering stages, interleaving
  channels and stage-major loops gave nothing).

## 3. What held the tolerances (Hanwell)

Native CPU, one Apple core, 48 kHz, puzzle DI 20 s (share of one core):

| step | defaults | Hanwell preset (reverb 2) | Full gain preset | gain+clip+master 10 | ref check |
|---|---|---|---|---|---|
| original (8x) | 4.53% | 6.81% | 9.91% | 6.70% | reference |
| A. Newton fixes (exact) | 4.51% | 6.86% | 7.93% | 5.41% | -170..-200 dB residual |
| B. reciprocals, fused lookups, skip identity biquads, exact PI cut-off bound | 3.88% | 5.91% | 7.26% | 5.06% | same |
| C. cab at base rate (matched biquads) — REVERTED | 3.79% | 5.54% | 6.95% | 4.94% | to 8 kHz 0.055 dB; 16-20 kHz ~1 dB bright: failed by ear, then by the 20 kHz check |
| D. coefficient tables (cubic per cell, float) | 3.65% | 4.78% | 5.79% | 4.60% | -142 dB re peak vs prior step |

At 96 kHz host rate: oversampling factor halves (same 384 kHz internal rate): 9.6% -> 3.8%.

FINAL after the cab revert (commit 334729a; old/new interleaved, loaded machine): native defaults 5.73 -> 4.12% (-28%),
presets Hanwell/Clean/Crunch -28%, Singing lead -44%, Full gain -48%, gain+clip+master 10 -24%; 44.1 kHz -18%;
96 kHz 10.3 -> 3.8%. The base-rate cab had been worth only 1-4% of that. WASM in Node: defaults -26%, Hanwell preset
-26%, gain 10 -24%, Full gain -41%. Browser worklet (DSP load, hidden pane): defaults 8.4 -> 6.2%, Hanwell 13.9 ->
10.1%, Crunch 14.2 -> 10.3%, Singing lead 18.9 -> 12.8%, Full gain 18.4 -> 11.6%.

Earlier figures with the base-rate cab (superseded), measured interleaved old/new on a loaded machine (absolute numbers ~25% higher than on a quiet one; ratios hold):
native defaults 5.90 -> 4.45% (-25%), presets Hanwell -32%, Clean -31%, Crunch -29%, Singing lead -40%, Full gain -43%,
gain+clip+master 10 -18%; 44.1 kHz -22%; 96 kHz -61%.
WASM in Node (best of runs): defaults 6.3 -> 4.6%, Hanwell preset 10.3 -> 7.4%, gain 10 7.3 -> 5.4%, Full gain 14.9 -> 9.2%.
Browser worklet (DSP load, hidden pane): defaults 7.8 -> 6.1%, Hanwell 13.4 -> 9.4%, Crunch 14.1 -> 9.5%,
Singing lead 19.5 -> 12.5%, Full gain 18.6 -> 10.9%.
Waveform residual vs reference: raw median -9.9 dB (the base-rate cab's ~1.5-sample phase lead), time-aligned median
-58 dB, worst -52 dB.

Techniques, biggest first:
1. **Fix the slow Newtons first** (hot settings were 2x the default cost). Profile at gain/clip/master 10 and at
   presets with effects, not just defaults. Hanwell had: a junction Newton with a finite-difference slope (3 table
   reads per step) starting from v0 (far from the root on an exponential: ~20 steps). Fix: the table interpolant's own
   analytic slope (one read), warm start from the last sample's drop, stop after a step < 1e-7 V (quadratic
   convergence -> error < 1e-12). A fixed-point (Gauss-Seidel) 2-port solve: skip the confirming pass when it can only
   repeat the last one, warm-start from last sample's currents.
   (Known siblings with the same pattern: Kintsugi.h:316 push-pull Newton, UH20Engine.h:189 LED solve.)
2. **Exact early-outs**: a per-cell bound (prefix max of |table| per row, binary search for the threshold) below which a
   gate surely draws nothing, so the early-out returns exactly what the full test would.
3. **Divisions -> precomputed reciprocals / divider constants** (supply, gates, stages). Rounding-level only.
4. ~~Linear filters after the last nonlinearity at base rate (the cab)~~ **REVERTED, 2026-11-28.** Plain bilinear at
   48 kHz is -3 dB at 8 kHz; Vicanek's matched sections were within 0.06 dB to 8 kHz but +0.15 dB at 10-12 kHz,
   +0.3 at 12-16 and ~+1 dB at 16-20 kHz. The owner picked the reference on the clean pair in the blind A/B ("higher
   fidelity") and leaned to it on crunch; high gain he couldn't tell. Matched biquads only track analog to ~0.4 Nyquist,
   so a cab with resonant lowpasses near 3-6 kHz can't be matched to 20 kHz at 44.1/48 kHz this way. It saved only
   ~2-3%. Keep a resonant cab at the oversampled rate.
5. **Catmull-Rom coefficient tables**: store c0..c3 per cell as float next to the points (`cubicCell`, `finalize()`
   after every table fill!), evaluate with 3 FMAs from one 16-byte load. ~5-15%. Every developer must call finalize()
   before the table is read (including tables read during later builds).
6. **Oversampling factor by host rate**: keep the internal rate (8x48k) and divide the factor at 88.2/96/176.4/192 kHz.

What did NOT pass or did not help:
- **4x oversampling: fails aliasing** by 9-15 dB at every hot corner (bands/loudness passed easily: worst 0.12 dB).
  6x and 7x also fail the +3 dB rule. Better decimation filters do not help: the aliasing is generated inside the
  oversampled band (tested with doubled Butterworth: no change).
- Fixed-length (KMAX) zero-padded network loops: no gain. Stage-major preamp loops, interleaving the two power
  channels: no gain (throughput-bound).
- Float math: not tried in the end; scalar float is no faster than double on ARM or in WASM (only the table
  coefficients are float).
- The checker's residual also has a time-aligned version (best constant delay to 0.01 sample, via the cross spectrum:
  cheap). Use it when a change shifts phase uniformly.
- Browser worklet CPU: serve docs/ via preview_start (a launch.json with python3 -m http.server), set Playback mode to
  "Real time" via JS, click Play, read the "DSP load" stat once a second; javascript_tool times out at 45 s, so start
  the measurement loop in the page and poll a window variable.

## 4. Pitfalls
- A parity test against the WASM build hashes the engine sources: rebuild docs/play/hanwell.wasm after any engine edit.
- Machine is shared: nice -n 10, at most 4 parallel jobs for render batches.

## 5. UH-20 findings (UH-20, 2026-11-28; branch `optimize` in the UH-20 repo)

The UH-20 is mostly Newton solves. 95% of its time went to the J201 stage, pair, gate and LED solves; filters and networks took
under 5%. So nearly all of the gain came from exact solver rewrites, and none from approximations.

Profile of the original engine, per 8x sample (ARM counter laps, `-DUH20_PROFILE=1`, `tools/uh20_prof`):

| stage | defaults | Drive 8, Master 9 |
|---|---|---|
| long-tailed pair | 141 ns (37%) | 326 ns (46%) |
| Q1 | 84 ns | 84 ns |
| Q2, Q3 | 61-65 ns each | 61-65 ns each |
| Drive stage | 0 | 131 ns |
| Clip LEDs (Lambert W) | 99 ns at Clip 5 | 99 ns at Clip 5 |
| everything else (rails, networks, filters, cab) | ~15% | ~15% |

What worked, all exact (waveform residual vs the reference engine: median -182 dB, worst -173 dB; bands 0.000 dB):
1. **Eliminate linear unknowns.**
   - A J201 stage with a linear drain load (i = G vd - J) is one equation in Id. 1-D Newton with the model's analytic gm/gds
     (`J201::idd`) replaced a 2-D Newton with a numeric Jacobian (3 model evaluations and a Gaussian elimination per step).
   - The long-tailed pair is one equation in the tail voltage. Each side is closed-form in saturation (Id is linear in Vds
     there). The slope comes from the implicit function theorem.
2. **Gate clamp early-out by a precomputed bias threshold** (bisection on Ig·rth = 1e-9 per knob move; the original test
   evaluated two exp() and a pow() on every call), then a warm-started analytic Newton when the gate conducts.
3. **Quadratic extrapolation** of each unknown from its last three samples as the Newton start.
4. **Curvature-based stopping.** Accept a step when |f''|·step²/(2|f'|) is under the tolerance. Only do this when the step
   provably cannot leave the saturation region; check the margins to cut-off and to triode. The bypassed stages then take one
   step. BUG I HIT: without the region guard (a side in cut-off reported curvature 0), the pair accepted a wrong point and
   one hot setting (AMP, everything 10) diverged from the reference at 0 dB. The bit-compare against the reference build at
   seven settings caught it. Keep that check.
5. LED string: Newton on the drop (one exp a step), warm-started, instead of Lambert W (6 logs).
6. Supply ripple from a re-anchored phasor; reciprocals.
7. Oversampling factor by host rate (same as Hanwell): 96 kHz 19.7% -> 3.5%.

CPU, interleaved best of 5, one core, puzzle DI 20 s:

| setting | original | optimized |
|---|---|---|
| defaults | 10.8% | 3.4% (-68%) |
| Drive 8 / Master 9 | 21.1% | 6.8% (-68%) |
| Clip 5 | 14.6% | 5.3% (-63%) |
| Master 10 / Volume 8 / Sag 10 | 21.1% | 5.4% (-74%) |
| Drive 10 / Clip 8 / Sag 8 | 26.4-29.6% | 9.8% (-65%) |

WASM in Node (best of 3): defaults 18.3% -> 3.9%, Drive 8 / Master 9 33.5% -> 8.1%. WASM gained more than native because
the old code's exp/pow-heavy gate test and numeric Jacobians cost relatively more there.

What failed the tolerances (dropped). The uniform oversampling cut failed as it did for Hanwell; tone and loudness pass
trivially (4x worst band 0.16 dB), and aliasing is the gate:
- 4x: Drive 10 at 1318 Hz rises +17 dB.
- 6x: +5-6 dB.
- 7x: passes the two gate tones, but probing more tones (523-2637 Hz) shows +3.6-4.6 dB at Drive 10. Probe more tones than the
  gate uses before trusting a marginal pass.

"Oversampling only where nonlinear" does not apply: every block from the input to the speaker sits between nonlinear
stages. The only linear block after the last nonlinearity is the REC cab, which costs about 1%, so it stays where it is.

Goldens: the exact rewrites keep the frozen goldens at -152 dB, the float32 floor of the files, so they still pass the
-100 dB test. Bit-identity is now claimed only for the reference build (`-DUH20_REFERENCE=1`: original solvers, 8x at
every rate), which is verified byte-identical to main.

UH-20 checker adaptation:
- The CLI is raw f32 mono, so the Renderer writes and reads f32 and returns a (n, 1) array with a 1 s tail.
- 23 settings, including the AMP output at clean, crunch, Drive 8 and bright/shift.
- The excerpts are the same four DIs and starts as Hanwell's.

## 6. Rindu findings (Rindu, 2026-11-28; branch `optimize` in the Rindu repo)

Rindu is mostly Newton solves too: V1, the Top Boost stage + follower (a 3-unknown Newton with a numeric Jacobian and the
gate junction's exp/pow in every evaluation), two J201 pairs (3 unknowns each), four gate clamps, the junction-string
limiter (Lambert W) and the LM3886 rail law. The chorus, echoes and hall already ran at the base rate.

Profile of the original engine at Torn chime (lap timer, `-DRND_PROFILE=1`, `rindu_bench_profile`; shares of the profiled
total): Top Boost + follower 32%, power pair 15%, phase inverter 14%, limiter 10%, coupled gates 7%, volume network + gate 6%,
V1 6%, LM3886 + speaker 5%, cab 1%, everything else under 1% each. Defaults: the same order (TB 32%, PI 13%, PP 12%,
limiter 10%, V1 9%).

Knock-out timing (replace one call by a stand-in, measure) is a useful cross-check of the lap profile: it showed the cab's
56 biquads a base sample cost ~14% of the exact-rewritten engine, far more than the lap profile's 1.6%.

CPU (best of 3 rounds x 5 passes, alternating reference and new builds in the same run, one core, puzzle DI 10 s, 48 kHz):

| step | defaults | Torn chime | reference check |
|---|---|---|---|
| original (8x) | 20.1-21.7% | 22.9-25.0% | reference |
| A+B. exact rewrites (below) | 9.4% | 10.7% | bands 0.000 dB, 0.000 LU, residual median -167 dB, worst -147 dB |
| C. cab HP + peaks at base rate, LPs at inner rate | 8.2% | 9.2% | worst band 0.079 dB (to 8 kHz), 0.030 LU, alias +0.5 dB |
| C'. 5.6 kHz peak back at inner rate (20 kHz rule) | 8.1% | 9.2% | worst band 0.092 dB to 20 kHz, 0.001 LU, alias +0.4 dB |
| D. factor by host rate (48 kHz stays 8x) | same at 48 kHz | | 96 kHz: 39.6% -> 7.9% |

Final, ratio to the reference in the same run: defaults 20.5 -> 8.1%, Torn chime 22.9 -> 9.2%, all on 10 25.3 -> 10.4%,
ember pushed sag 10 25.9 -> 8.8%, Kintsugi Station preset (chorus/echoes/hall) 20.6 -> 8.4% (-59 to -66%). 96 kHz -80%.
Full amp_sanity 131 checks 0 FAIL; 11 tones x 7 hot corners all within +0.5 dB of the reference (exact measure).

Final profile (Torn chime, lap shares): Top Boost + follower 24%, V1 14%, limiter 13%, power pair 13%, phase inverter 12%,
coupled gates 9%, LM3886 + speaker 6%. Every Newton now averages ~2 model evaluations a solve; the rest is the floor of an
exact solve at 384 kHz.

What worked, all exact unless noted:
1. **Exact Jacobians** for the 3-unknown Newtons (`J201::idd` gives gm/gds; `J201::igd` the gate current and its slope with ONE
   exp: N = 1 and Nr = 2, so the diffusion exponential is the square of the recombination one). The pair's 3x3 eliminates
   in closed form (each drain current enters only its own side and the tail); the Top Boost's Jacobian is tridiagonal with a
   negative diagonal that stays negative through elimination, so no pivoting.
2. **Linear extrapolation** from the last two samples as the Newton start (2.9 -> 2.0 evaluations a solve).
3. **Proven small-step acceptance.** After a FULL (unlimited) Newton step, the residual is exactly the Taylor remainder of
   id along the step (the linear parts cancel). Shichman-Hodges is C1 for vds > 0 (saturation/triode/cut-off join with equal
   gradients; vds = 0 is a kink, so require vds > 0 at both ends of the step); the largest Hessian norm is 4.7 Beta (triode),
   so |residual| <= 3 Beta |dv|^2. |dv|^2 < 1e-13 V^2 then guarantees the original tolerance (1e-15 A) without evaluating.
   Gate junction terms between -50 and 0 V add < 1e-21 A. Guards: vds in (0, 40], vgs <= 39, gate voltage in [-50, 0].
   (Same idea as the UH-20's curvature stop; the region guards are what keep it honest.)
4. **Gate-clamp test precomputed** as a voltage threshold per source resistance (`J201::openBelow`, bisection to adjacent
   doubles), exact slope in the conducting solve.
5. **Junction strings** (limiter, Clip LEDs): Newton on the string voltage from the last sample's (one exp a step; f is
   convex, so it converges from either side; step < 1e-8 V leaves < 1e-15 V), Lambert W fallback after six steps; current
   from KVL, (|v| - x)/rt. The original's is*expm1(x/nvt) multiplies a 1e-14 V error in x by up to 230: the fast one is
   more accurate, so a test comparing them needs the original's rounding as its limit.
6. **A cubic Hermite table** for the recombination factor ((1 - v/Pb)^2 + 0.005)^(M/2) under reverse bias (-32..0 V, 1/64 V
   cells, within 2e-9 -> 2e-20 A). End the grid exactly at the 0.99 Pb knee or the error near it is 4e-4.
7. Rail law: skip both pow() while (x/lim)^8 < 1.1e-16 (the divisor is exactly 1).
8. Reciprocals, Thomas solve, static-member table (no guard per call): rounding level, small.

What failed the tolerances (dropped or reworked):
- **The whole cab at base rate: FAILED** (bands up to 2.2 dB at 8 kHz on Red Rocks with swell; plucks glass 9 +0.34 LU).
  The amp's ultrasonic content (40-100 kHz, ~30 dB under the playing on bright plucks) was being removed by the cab's
  low-passes BEFORE the 19 kHz Butterworth decimator; moved after it, the decimator's stopband (~52 dB at 40 kHz) folds it
  onto 8 kHz, where the cab's rolloff leaves the reference band 68 dB under the loudest one. FIX that passed: keep the two
  cab low-passes at the inner rate and move only the high-pass and the peaks (matched sections).
  Hanwell's cab passed whole; check your amp's ultrasonic content before moving a low-pass after the decimator.
- **After the 20 kHz rule** (2026-11-28): the matched 5.6 kHz peak (+12.9 dB, Q 2.1) is 0.14 dB off the inner-rate one at
  16-20 kHz (0.20 dB at 44.1 kHz). It went back to the inner rate; the high-pass and the 900/1127/1661 Hz peaks stay at the
  base rate (together within 0.07 dB to 20 kHz at 44.1 and 48 kHz). Check each matched section to 20 kHz at BOTH 44.1 and 48
  kHz: the low ones are exact (<0.01 dB), the broad 900 Hz one 0.08, the high peak not.
- **7x at 48 kHz: passed the gate (worst +2.9 dB) but FAILED on more tones** (a UH-20 lesson, confirmed): 11 tones
  523-2637 Hz x 7 corners showed all gain 10 +5.2 dB at 1568 Hz, volume 10 +3.3 dB at 2093, sag 10 +5.0 at 1047. Dropped;
  48 kHz stays 8x. 6x fails the gate itself (+7.5 dB at all gain 10, 1318 Hz), 4x by 20 dB.
- Two engines interleaved sample by sample: no gain, but that test is weak here (one tick is thousands of instructions,
  beyond the out-of-order window), so it does not prove throughput-bound. Thomas/reciprocal micro-rewrites gained ~0.
- noinline/cold fallbacks: no change.

Checker pitfalls (Rindu):
- **Integrated loudness gating flips on decaying signals.** The 2 s plucks + 6 s tail put a 400 ms block right at the -10 LU
  relative gate: a 0.01 dB rms change moved integrated loudness by 0.34 LU (every block identical to 0.1 dB). The fix above
  removed the trigger, but the plucks' loudness rows remain fragile. Worth an ungated or block-median loudness for the
  synthetic signals in the shared checker (not changed here: the master copy is Hanwell's).
- Effects: modulation (chorus LFO, echo wow, hall) starts at phase 0 in every render, so the CLI is deterministic and the
  reference renders repeat exactly (--tight 0.000 dB); no special handling needed.
- Rindu adaptation: 22 settings (default, bare chime, torn chime, glass 9, ember pushed, clip 5/7, sag 5/10, all on 10,
  chorus/echoes/hall/swell typical and max, four presets with effects); the same four DI excerpts and starts; 6 s tail.
- verify_rindu.py runs the engine's amp() at 384 kHz: with a host-rate factor, plugin_nodes prepares at 96 kHz x 4.
- `amp_sanity.py` defaults to os.cpu_count() jobs: pass --jobs 4 on this shared machine.

## 2026-11-28: what changed for optimization gates (CHANGELOG round 3)
- The reference engine is now the 32x build, not 8x. Re-render `tests/reference/` with `--write --cli build/<amp>_cli_ref32`.
  Optimizations are then judged against converged ground truth, and the 8x engine's own error is visible (Rindu Glass 10: +2.84 dB
  at 20 kHz; Hanwell Feedback 10: +0.71 dB).
- reference_check's aliasing gate is the masked-audibility margin (`perceptual.alias_audibility`), not -50 dB raw. "Lower oversampling failed the aliasing gate"
  should be re-judged under it. The masked check shows that at 44.1 kHz the Butter8 decimator, not the oversampling factor, sets the
  audible aliasing below the fundamental: even 32x fails there. A steeper decimator is the cheaper fix.
- Near-identical A/Bs are gated by PEAQ (`peaq.py`, ITU-R BS.1387 basic): ODG drop at most 0.05, alongside the third-octave ±0.5 dB
  rule to 20 kHz.

## 2026-11-29: the aliasing gate is now on real playing
- amp_sanity's `alias_music` and reference_check's DI "music NMR" are the aliasing gates. Both use `perceptual.music_alias_nmr`:
  the engine's error against its 32x build, judged against the 32x output's own masking threshold, on the owner's DIs, at a 0 dB limit.
- The tone checks (`alias_masked`, and reference_check's tone rows) are now diagnostics (WARN).
- The owner heard nothing at UH-20 corners that the tone model put 12-38 dB over. On real playing those corners read -26 to -27 dB.
- So "a lower oversampling factor fails aliasing" should be re-judged on alias_music. The pure-tone stimulus is far harsher than
  playing.
