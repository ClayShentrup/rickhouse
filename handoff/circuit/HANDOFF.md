# Handoff: the Rickhouse circuit (2026-12-27)

Rickhouse is an open-source guitar amp: a JFET preamp and an LM3886 power stage, voiced for a Telecaster at the edge of breakup. One circuit is both the hardware and the plug-in. This pack is about the CIRCUIT: the ngspice netlist, the parts list, the build guide and the checks. The plug-in's engine (C++) has its own pack.

"REPO" is the Rickhouse repository, "PACK" the folder this file is in. The newest state of the circuit is the working branch `wip` (commits below; a published branch may be one snapshot of it).

## Goal
Every check passes on one commit; lock the circuit; the engine is built from it; release 1.0. Nothing of Rickhouse has ever been released.

## Decided
- Analog only: no microcontroller, no digital pots, no tubes.
- Clip is a 12-position switch (0 to 11), six decks, make before break, wires of 10 and 15 cm, ladder resistors 0.1 %. When it's turned, the jump must stay at or under .95 of a plain 3 dB step as drawn, and 1.00 with the resistors at the ends of their tolerance.
- The Master's default is 5.3, with 511 ohm above both its gangs. The presets' Master numbers move once, together with Clip's: 4 to 4.27, 4.25 to 4.54, 5 to 5.34, 5.5 to 5.86, 6 to 6.39, 6.75 to 7.17, 8.25 to 8.72.
- Bass and Treble have made-to-order tapers. Defaults 3.3 and 7.0.
- Q2's bias is stiff: a follower holds its source, a trimmer sets it once per amp (11.2 V at TP2 on a 10 megohm meter).
- A harder pick may sink by at most .7 phon after its attack.
- The enclosure's inside depth is 54 mm.
- The guide says that Clip 0 to 2 hardly changes the sound, and that Clip can tick while a chord rings.

## Proven
The "netlist number" is a hash of the finished circuit (`python -c "import sys; sys.path.insert(0,'../spice'); import netlist as N; print(N.src_hash())"` in REPO/hardware/verify). A result counts only for the number it was read on.

| Commit | What | Netlist number |
|---|---|---|
| 92ab2c3 | DESIGN's hum section on be8306d's figures, text only | 97161a1c23d1 |
| 28cc264 | Treble's taper, default 7.0; the web page's knobs at the amp's real defaults | 97161a1c23d1 |
| be8306d | Q2's stiff bias | a4e8582e0173 |
| 893b144 | Clip's turn check prints more, no circuit change | 57b17965bffd |
| e168e5f | Bass's taper, default 3.3 | 57b17965bffd |
| 919fbe3 | Clip's switch with six decks and its own wires | 9e22f5b5883a |
| 8db970e | The Master's default 5.3 | 7a8eb3c9b9c4 |

28cc264 only moves Treble's knob numbers, but its hash is new, because the taper is part of it. The circuit's parts are be8306d's. Its own checks: `gate_28cc264.txt`, all PASS.

On be8306d (tables in PACK/results):
- `gate_be8306d.txt`: the fast tier, parts list, DC offset, leakage and loop stability: all PASS.
- `q2_bias_rows.txt`: "q2rest: PASS, 0 rows". Drain within .37 V of a limit of .38; hiss -56.2 dBV(A) at the defaults, -30.5 with Gain and Master at 10; bias loop 66.8 degrees.
- `q2_parts_and_temperature.txt`: "q2bias tone: PASS, 0 of 15 rows over 0.5 dB or 3 dB of H2".
- `q2_lost_contacts.txt`: 36 rows, a lost contact or forgotten trimmer never makes the amp louder.
- `hum_lines.txt`: "supply_hum heard: 0 of 85 lines count". With the ripple of the +15 and -15 V rails added by calculation (`hum_with_15V_ripple.txt`) still none counts; the nearest line is 16 dB under the threshold of hearing and 22 dB under the hiss.
- Hard picks no longer sink too far, and very low frequencies at the speaker stay at 1.23 V of 2.25 allowed. Both were read with private recordings, so there is no table here.

The engine has be8306d's values (its commit cf5eaaf). It has to be regenerated once for Treble's taper (28cc264); no resistor or capacitor changed.

## Open
1. **Clip's turns: the one open design question.** With the new Q2 the engine's fast map puts three turns over its own limit of .884: 0 to 1 at .960 and 1 to 2 at .906 (Gain 10, Master 10), 10 to 11 at .897 (Gain 8, Master 10). The map is only a filter; ngspice decides (.95 / 1.00). Not one of the three has been read in ngspice.
2. **Clip's ladder.** `results/clip_ladder_P7_candidate.json` is a candidate with other values at 4, 5 and 6. Per position 0 to 11: the resistance from the ladder's start in decks A, B, C, D (ohm), then the fixed capacitor (F). It passed the engine's other checks; the turns above are what is open. It is NOT in the repo; REPO/hardware/spice/design.py `CLIPS` has the older ladder. Positions 0, 1 and 2 are the same in both, so turns 0 to 1 and 1 to 2 can be read now.
3. **After the ladder is final:** every turn's registered run (`scripts/reg_q.sh`; hours each; never started), lost contacts at changed positions (`clip_lost.py`), hiss, `clip_turn.py control`, and all soft notes after loud ones (`scripts/soft_after.py`).
   Clip's rows at the hard level that were read before be8306d don't count any more, nor do DESIGN.md's figures for what a hard chord leaves over: its test chord changed.
4. **Recordings go into the netlist as straight lines between 48 kHz samples.** That costs .3 dB at 5 kHz and 1.3 dB at 10 kHz. `scripts/feed_apply.py REPO` mends it. It must be its own commit, before the turns and before the final comparison of engine and netlist. Repeat one old row afterwards; if it moves more than .02 on a limit or .05 dB, list what else is affected.
5. **The +15 and -15 V regulators' ripple** is missing from `supply_hum.py` (it leaves both rails ideal), while Q2's new bias doubled the way from -15 V to the speaker. By `scripts/hum15.py` it's harmless. Build it into supply_hum.py.
6. **Protection block, on hold.** The speaker switch and mute block come from the UH-20 amp's newest design. Until it's taken over here, results of click, window and mute checks don't count. Three known FAILs in `offstate_rh.py` belong to it.
7. **Sag senses the speaker's current;** a study says sensing its voltage is better. Prove it in ngspice before committing. Until then results with Sag above 0 don't count.
8. **Smaller things:** remove study switches (`RH_...`) and unused tools (`tools/surrogate.py`, `q2stage.py`, `q2stage.c`, `remic.py`, parts of `curves.py`; `clip_drive`, `shade_env`, `shade_real`), DESIGN's paragraphs on the withdrawn surrogate; an op-amp macro passes its rail by 4 V for .02 ms (take it with the clamp-diode check); DESIGN's silent-turn figures and its eleven-pair table are old; CPD0 (50 uF) in the parts list; the board's price.
9. **Before release:** old commits contain home-folder paths, so publish from a cleaned history; search tracked files for private names and paths; check that the parts are in stock; merge `wip` with the branches `reverb` and `design`.

## Next three steps
1. Commit the band-limited feed (4 above).
2. Read turn 0 to 1, then 1 to 2, in ngspice: `CT_THREADS=1 CT_NEAR=.0596 python clip_turn.py whole 0 --deck D` in REPO/hardware/verify, then `whole 1`. This plays the hard chord through the whole amp at Gain, Master, Treble and Bass 10, turns up and down, deck D 5 ms late. CT_NEAR is the moment within the test chord's period; .0596 is the engine map's worst for these two. The switch bridges: at 0 ms A, B, C join both positions, at 5 ms D joins, at 20 ms A, B, C let go (the jump), at 25 ms D lets go. Then the same with `--ends`. (`--check`, which `reg_q.sh` uses, gives no verdict: it only holds the quick circuit against the whole amp.) The other moments are in the engine's pack, `turns/over_884.json` (`start_of_period` = CT_NEAR; "early" = add `--early`):

   | Turn | Gain | Worst | Second | Third |
   |---|---|---|---|---|
   | 0-1, 1-2 | 10 | up, D late, .0596 | down, D early, .1592 | down, D early, .882 |
   | 10-11 | 8 | up, C early, .7514 | up, D late, .0263 | down, A early, .1294 |

   `whole` is fixed at Gain 10 and uses `clip_chord.txt`, the chord at Gain 10. For 10-11 give both a Gain of 8 first (the engine's pack has that wave in `turns/waves`). The engine's list of turns isn't complete either; its HANDOFF.md says what is missing.
3. Over .95 or 1.00: change Clip's resistors, in the engine first (its pack has the turn map and the size and hold checks), then in the netlist. At or under: take the ladder (P7 or the committed one), commit it, then do 3 above.

## What was cut when this was written
- Hard picks in the netlist for two more recordings, and a soft note after a loud one at Clip 7 (Clip 5 is done: -.63 dB, the engine -.64). The picks need private recordings. The note can be repeated: `python scripts/soft_after.py REPO out.npz` after setting the knobs in its last lines to Treble 0, Bass 10, Clip 7 and the tone's stop from 270 to 90 degrees. The engine says -.67 dB at Clip 7 against a limit of 1 dB.
Nothing else was stopped. The registered turns were never started.

## Scripts in PACK/scripts
Give REPO as the first argument unless noted.
- `feed_apply.py`: the band-limited feed (open 4).
- `gate.py REPO MESSAGE.txt none.json CHECK...`: runs the checks named and commits only if all pass. Before be8306d these ran: `selftest.py`, then the gate with `parts_check offset_dc film_leak stageloop "clip_turn planted"`.
- `j2rows.py` (Q2's bias rows; its `same`, "before" rows need a checkout of 893b144 named in J2OLD), `flt2.py` (lost contacts), `meter.py` (what a meter reads at TP2), `hum15.py` (open 5; needs REPO/work/supply_hum_lines.json, a copy is in PACK/results).
- `hum_doc.py`: wrote DESIGN's hum section from the table.
- `soft_after.py`: a soft note after a loud tone; `after2.py`: the same file read the engine's way. `reg_q.sh`: the registered turns. `detach.py LOG CMD...`: starts a long job.

## Setting up Linux
1. **ngspice 47**, built with XSPICE (the checks use its `filesource`) and KLU. Distributions often have an older one; build from the ngspice-47 source: `./configure --enable-xspice --enable-cider --disable-debug --with-readline=yes && make && sudo make install`. Needs a C/C++ compiler, bison, flex, libreadline. `ngspice` must be on PATH; also `export NGSPICE=$(command -v ngspice)`, because `macro_supply_family.py` otherwise looks in a Mac folder. All results here were read with version 47; another version can move or stall a run.
2. **Python 3** (here 3.15.2): `pip install numpy==2.5.5 scipy==1.18.1 soundfile==0.14.0 pyloudnorm==0.2.0 matplotlib==3.11.2`. Reading Opus needs a libsndfile with Opus (the wheel has it).
3. **Two folders**, by environment variable or in REPO/work/local.json: `RH_SUITE_DIR` = the family's test suite (in the engine's pack, `suite`), `RH_DI_DIR` = the four public recordings as WAV. They are in the engine's branch under docs/play/recordings as .opus; convert to 48 kHz WAV with the same names. They have been through Opus, so figures can differ slightly from those read with the originals.
4. **Test:** `cd REPO/hardware/verify && python selftest.py`: a few minutes, every line "exit 0". This Linux recipe is written from the scripts; it has not been tried on a Linux machine. If selftest's figures differ from `results/gate_be8306d.txt`, find out why before going on.
5. Whole-amp runs take minutes to hours on one core each and write large folders to REPO/work (git-ignored).

The solver sometimes stops with "Timestep too small" or a refused operating point. That is chance, not the circuit: move a knob by .01 or shift the input by a few ms and run again.

**Can't be done there:** hard picks and very low frequencies on the private recordings (use the public ones and the synthetic plucks); listening; bench measurements.

## Only on the owner's Mac
| What | Why it stays |
|---|---|
| Private guitar recordings, the picks cut from them, and every wave and result made from them | private |
| Makers' data sheets | not ours to copy; the parts list names every part |
| Raw simulation outputs, about 20 thousand folders | size; every one can be computed again |
| The day-by-day log and older worktrees | working notes; what matters is here or in REPO/hardware/DESIGN.md and LEDGER.md |
| The commit history of `wip` | old commits contain home-folder paths |
