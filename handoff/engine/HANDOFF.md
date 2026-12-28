# Rickhouse, the engine: handoff (2026-12-27)

This file is `handoff/engine/HANDOFF.md` on the branch `handoff/1.0` of github.com/ClayShentrup/rickhouse. The circuit's own handoff is in `handoff/circuit/`; read both. Paths beginning with `repo/` start at the repository's root, other paths start here, in `handoff/engine/`. **All commands are run from the repository's root.**

The branch is one snapshot commit of the engine's local commit 7712571. The commit names in this file (cf5eaaf, 7712571, be8306d, 92ab2c3) come from the local history on the owner's Mac and can't be looked up on the branch. What the branch holds: engine and circuit both at netlist 97161a1c23d1, with Clip's OLD ladder.

## The goal
Rickhouse is an open-source guitar amplifier: a real circuit (JFETs, class AB power amp) and a plug-in that simulates exactly that circuit. This part of the work is the simulation ("the engine", `repo/source/dsp/Rickhouse.h`) and its proof: it must give the circuit simulator's result (ngspice), pass the amp family's test suite with 0 FAIL, and be ready for CI. The circuit itself (`repo/hardware/`) is a separate job with its own handoff. Nothing is released without the owner's word.

## Words
- **Netlist / circuit simulator**: `repo/hardware/spice/netlist.py` builds the ngspice deck; `design.py` has the values. `netlist.src_hash()` names a version, for example a4e8582e0173.
- **Null**: engine less circuit simulator, in dB below the signal.
- **Clip**: a switch with 12 positions (0 to 11) and four resistor decks, A to D. The **ladder** is its table of resistors.
- **Turn**: Clip moved one position while a chord plays. The contacts touch both positions for 20 ms; one deck may be 5 ms late or early. The **reading** is the jump at the speaker divided by the jump of a 3 dB volume step, so it should stay under 1.
- **Map**: the engine's quick reading of all turns (`turns/`). It only filters: over .884 there, the circuit simulator decides.
- **Harder is never quieter**: a harder pick may not sound more than .70 phon less loud than a softer one; .79 with parts at the ends of their tolerance.
- **J2**: the second gain stage.

## Decided
- J2's final version: RL2 180k, CC2 47 nF, RS2A 590, CS2B 3.9 uF, RD2 82k, bias from a follower through 150 ohm (RS2F), drain at rest 11.3 V, RB3F 4.64k, RL4 680k, CC4 10 nF, CMXD 4.7 uF. It is in the circuit and in the engine.
- Treble's taper at knob 0 to 10: 0 2.5 5.6 11.1 19.8 31.5 45.1 59.6 73.8 87.4 100 % of the track; default 7.0. It is in the circuit and in the engine.
- Bass's taper is in (default 3.3). Default Gain 8, Master 5.3.
- Ladder **P7** is the candidate (`turns/search/P7.json`, running totals per position). It differs from the ladder in the circuit today (`P2rF.json`) only at positions 4, 5 and 6. It becomes final when every turn passes. Resistors per deck, position in brackets:
  - A 73.2(1) 26.1(2) 200(3) 1020(4) 1720(5) 2340(6) 2460(7) 4120(8) 5620(9) 7680(10) 10500(11)
  - B 21.5(1) 8.45(2) 59(3) 309(4) 517(5) 706(6) 741(7) 1240(8) 1690(9) 2320(10) 3160(11)
  - C 47.5(1) 210(2) 140(3) 60.4(4) 45.3(5) 284(6) 86.6(7) 205(8) 88.7(9) 88.7(10) 232(11)
  - D 634(1) 1470(2) 796(3) 459(4) 1090(5) 3120(6) 1820(7) 2260(8) 1500(9) 324(10) 3400(11)
- Every resistor on the Clip switch is 0.1 %.
- Limits for a turn: .95 in the circuit simulator as it stands, 1.00 with the resistors at their ends. In the readings the mean of one capacitor's charge (CJO) is put right after each contact; CMXD and CC4 may not be.
- Clip is described as a subtle texture control. No text may claim more.

## Proven
| What | Result | On | File |
|---|---|---|---|
| Unit tests; left-out list | "rickhouse_tests: 0 failed"; "unexplained: none" | 7712571, netlist 97161a1c23d1 (this branch) | |
| Engine against circuit on a real hard pick | the louder pick falls -.419 dB in the engine, -.421 in the circuit; largest third .09 dB | cf5eaaf, netlist a4e8582e0173 | results/null_J2_red.txt |
| Parts the engine leaves out | none unexplained; all together .029 dB at most | same | results/leftout_J2.txt |
| A soft note after a loud one | "Rickhouse: 0 failed of 8 checks, 0 not covered, tier quick" | cf5eaaf | results/after_loud_J2.txt |
| Harder is never quieter, worst setting | .592 phon typical, .716 with parts at their ends | study build with the same J2 | results/full28_B18.txt, onesum_B18.txt |
| P7: level at rest between positions | 0 failed of 22 | study build | results/p7b18_hold.txt |
| P7: Clip's halves, limit .985 | 0 of 5 judged settings over; worst .9847 | study build | results/halves12_p7b18.txt |

The rows on cf5eaaf were made just before Treble's taper went in and have not been run again on 7712571. No resistor or capacitor has changed since. The null and the soft-note test read Treble only at 0 and 10, where a taper makes no difference.

"Study build" = the engine with these same values set by hand, made before the circuit had them (`turns/source` is that one). It agrees with cf5eaaf to between -66 and -78 dB, at four settings with the tone knobs at 0 or 10, where the tapers can't differ.

## Open
1. **Turns over .884 on the map** (`turns/over_884.json`: worst moment and two more each):
   | Pair | Gain | Direction | Out of step | Jump at | Start (part of the period) | Map |
   |---|---|---|---|---|---|---|
   | 0-1 | 10 | up | D late | contact 3, 20 ms | 0.0596 | 0.96 |
   | 0-1 | 10 | down | D early | contact 1, 0 ms | 0.1592 | 0.918 |
   | 0-1 | 10 | down | D early | contact 2, 5 ms | 0.882 | 0.792 |
   | 1-2 | 10 | up | D late | contact 3, 20 ms | 0.0596 | 0.906 |
   | 1-2 | 10 | down | D early | contact 1, 0 ms | 0.1592 | 0.856 |
   | 1-2 | 10 | down | D early | contact 2, 5 ms | 0.882 | 0.763 |
   | 10-11 | 8 | up | C early | contact 3, 25 ms | 0.7514 | 0.897 |
   | 10-11 | 8 | up | D late | contact 3, 20 ms | 0.0263 | 0.848 |
   | 10-11 | 8 | down | A early | contact 1, 0 ms | 0.1294 | 0.766 |
   All at Master, Treble and Bass 10, Shade 5, Sag 0, read at every moment. The map's limit is exceeded at only a few moments: 1-2 at 6 and 10-11 at 12 of 76824.
   Cause of 0-1 and 1-2: with deck D alone out of step, the mean voltage at Shade's output moves from 27 to 295 mV and the capacitor CMXD has to follow. The cause of 10-11 has not been looked into.
   **Change no resistor before the circuit simulator has read these turns.** On a sister amp the map read 1.07 where the circuit had .865.
2. **The list of turns isn't complete:**
   127 of 198 readings are made (18 settings x 11 pairs), at Treble and Bass 10. The rows for Gain .5, 1, 2, 5, 8 and 10 at Master 10 are complete. Missing:
     - 3/10: 1-2, 3-4, 5-6, 7-8, 9-10
     - 3.75/10: 0-1, 2-3, 4-5, 6-7, 8-9, 10-11
     - 4/10: 1-2, 3-4, 5-6, 7-8, 9-10
     - 6/10: 0-1, 2-3, 4-5, 6-7, 8-9
     - 7/10: 1-2, 3-4, 5-6, 7-8, 9-10
     - 8.5/10: 2-3, 4-5, 6-7, 8-9
     - 9/10: 3-4, 5-6, 7-8, 9-10
     - 9.25/10: 2-3, 4-5, 6-7, 8-9
     - 9.5/10: 1-2, 3-4, 5-6, 7-8, 9-10
     - 10/5.3: 0-1, 2-3, 4-5, 6-7, 8-9, 10-11
     - 8/5.3: all pairs
     - .5/5.3: all pairs

   Besides the three pairs above, only one reading is over .884: 0-1 at Gain 9.5, .907 (every second moment only). It climbs steeply there, from .584 at 9.25 to .960 at 10, and 1-2 at 9.5 is not read. Next highest: 10-11 at Gain 8.5 (.859) and 7 (.852).
   Gain 0 is silent in this amp, so .5 stands in for it. Also not read: the worst pair at Master 7 and at the tone corner, the held-out Gains 3.5, 5.5 and 7.5, and most pairs' highest at every moment.
3. **The grid of "harder is never quieter"** (89 tone settings x Clip 0, 6, 11 x both outputs, about 11.5 hours on the Mac) has not been run on the final circuit. It needs the final ladder in the circuit first. Ask before starting it.
4. **The presets' numbers are out of date** (`repo/source/Presets.h`, the suite's settings, the sample labels, the browser player's build in `repo/docs/play`). They were chosen on the old Treble, Bass, Master and Clip scales, so on this branch the presets don't sound as intended. They are renumbered once, after the ladder is final. Old to new: Treble by the taper above (the old pot was linear: old 6 = 60 % = new 7); Clip 3 is 4, 8 is 9; Master 4 is 4.27, 5 is 5.34, 6 is 6.39, 8.25 is 8.72. For Bass see `reference/renumber.py`.
5. After that, in this order: Tight Crunch's Clip position read again; the renumbering; Shade's range at hot settings (only 1.9 to 2.0 dB from end to end, 71 % of it in one half: find out whether that is physics or one part); Sag (a faster tail at high Sag, cure known: sense the supply's voltage through 18 to 24 ohm, not the current; that cure was planned with the op-amp quarter that J2's follower has since taken); the full suite to 0 FAIL; the final null; CI files; the CPU figure on a quiet machine.
6. In the final null: D3 hard still reads .17 phon apart in the first 20 ms, stage s4 nulls less well than the rest (-23 dB on the hard pick), and a steady .03 to .05 phon between engine and circuit is unexplained.

## The next three steps
1. Finish the list of turns: `sh handoff/engine/turns/build.sh`, then `python3 handoff/engine/turns/turns.py run` (two at once: `turns.py run 0 2` and `turns.py run 1 2`), then `turns.py read`. One reading takes 1 to 1.5 minutes on the Mac. Readings already made are taken from `results/turns_read.csv` and skipped.
   - Then each pair's highest at every moment, with decks B and C in their exact form: `python3 handoff/engine/turns/gains.py GAIN/MASTER/PAIR`, for example `10/10/0` for Clip 0 to 1.
   - Then the worst pair once at Master 7 and once at the tone corner, at its worst Gain. (For the tone corner make the chord's wave with `CPD0=50 handoff/engine/turns/gaowave GAIN TREBLE BASS FILE`.)
   - Last the held-out Gains 3.5, 5.5 and 7.5 (`LIST="3.5/10 5.5/10 7.5/10" python3 handoff/engine/turns/turns.py run`): one that reads .03 or more above its neighbors means the list is too coarse.
2. Have every pair over .884 read in the circuit simulator, at the moments in `over_884.json` (`repo/hardware/verify/clip_turn.py`; that's the circuit job's tool). Limit .95, and 1.00 with resistors at their ends.
   - If 0-1 or 1-2 fails: deck D's value at position 1 shares the step between the two. Evening them gives about .93 each by averaging (not tried). Then read hold at positions 1 and 2, the halves from 0, and turns 0-1, 1-2 and 2-3 again.
   - If that isn't enough, the next place is Shade's mean, not more resistor values.
3. If all pass, P7 is final. Put it into `repo/hardware/spice/design.py`, then `python3 tools/gen_engine_values.py` (it stops if the circuit's structure has changed, not only its values), build, unit tests, the null, after_loud.

## A plain Linux machine
- Packages (Debian or Ubuntu names): `build-essential cmake git ngspice ffmpeg python3-venv libsndfile1`. The Mac used ngspice 47; an older one may take different steps, so compare its first null with `results/null_J2_red.txt` before trusting it.
- Repository: `git clone`, `git checkout handoff/1.0`, `git submodule update --init extern/rootstock`. JUCE and clap-juce-extensions are only needed for the plug-in.
- Python: `pip install numpy scipy soundfile pyloudnorm pyyaml matplotlib`. The suite ran with numpy 2.2.6 and scipy 1.14.1. The loudness test in phon needs `mosqito==1.2.1` in an environment of its own; name its interpreter in AMP_PHON_PYTHON.
- Engine: `cmake -B build -DRICKHOUSE_PLUGIN=OFF && cmake --build build --target rickhouse_cli rickhouse_cli_taps rickhouse_tests && build/rickhouse_tests`
- What the engine leaves out: `python3 tools/left_out.py --list`
- Null: `python3 handoff/engine/null/null_pick.py .`. Both sides get a band-limited input. Never join 48 kHz samples by straight lines for this: that alone made up to .33 phon of false difference.
  Its short test on the Mac (`null_pick.py . .16`, about 5 minutes; the full .5 s takes some 15) gave -.376 dB for the circuit and -.375 for the engine at the speaker. From the stage behind the mixer on it shows a constant delay of 137 us. That appears to be the engine's own wait for its reverb converters, so read the column with the delay taken out.
- Suite: `suite/` is the family's suite at its commit 3f74a65. Commit the engine first, because the suite compares the build with the checked-out sources. Then:
  `python3 handoff/engine/suite/amp_sanity.py --stamp build/rickhouse_cli --spec handoff/engine/reference/spec_J2.json` and then `python3 handoff/engine/suite/amp_sanity.py handoff/engine/reference/spec_J2.json --cli build/rickhouse_cli --tier quick --only after_loud --jobs 1`
- The suite looks for the four guitar recordings as WAV in `$AMP_REFS/web-recordings/`. Decode them from `repo/docs/play/recordings/*.opus` with ffmpeg to 48 kHz mono, same names. The originals were uncompressed, so readings can differ in the last digits. Checks that need the reference amps' measurements report "not covered".
- Tested on the Mac in a fresh clone with this folder in place: `turns/` (Clip 1-2 at 10/10 gives .906 again), the build, the unit tests, the left-out list and the suite's stamp. `null/` was tested against the working tree. **Nothing here has been run on Linux.**

What can't be done there: auval and anything that opens a Mac plug-in (CI does that), the comparison with the reference amps, the final CPU figure (it is given for the owner's Mac).

## Rules that matter
- The engine follows the circuit. A failing check is cured at its cause, never by an exception for one setting. Limits aren't moved to let something pass.
- A result counts only with its summary line quoted and the commit it was made on.
- The generated `RickhouseValues.h` is never edited by hand.
- Public files hold no private names, home paths or recordings other than the four that are in the repository. American spelling.
- Sound files are Opus at 128k, made from WAV.

## Only on the owner's Mac, and why
- His private Telecaster takes, the readings made from them, and every render or circuit run that holds a piece of a recording: private, or too large.
- Measurements of the reference amps (the suite's `$AMP_REFS`), used for a few limits: not ours to pass on.
- The family's internal rule book and the coordinator's notes (~/amp-coord).
- About 100 study builds and the full log of this work (~/rickhouse-eng-work, STATE.md): superseded; what still holds is in this file.
- The maps of the turns at full resolution (about 100 MB): `turns/results/turns_read.csv` has their highest readings.
- Runs that were stopped halfway: the whole suite's self-test on commit 3f74a65 has NOT been completed (after_loud's own self-test passed), nor the list of rows that the suite's new "not monotone" rule changes on the sister amps.

## In this pack
`turns/` the turn map, portable · `null/` engine against circuit, portable · `suite/` the family's suite · `results/` tables as text · `reference/` older scripts for porting, see its README
