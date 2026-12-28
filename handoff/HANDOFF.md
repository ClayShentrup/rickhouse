# Rickhouse 1.0: two halves

- `circuit/HANDOFF.md`: the netlist, the parts, the build guide and their checks.
- `engine/HANDOFF.md`: the plug-in's simulation of that circuit, the turn map for the Clip switch, and the shared test suite (`engine/suite`).

Read the circuit's first. Both halves on this branch belong together: netlist number 97161a1c23d1.

**Where to start.** One design question holds up everything else: does Clip jump too much when turned between 0-1, 1-2 (Gain 9.5 to 10) and 10-11 (Gain 8), with Master at 10? The engine's quick map says slightly (.90 to .96); ngspice hasn't read any of them, and it decides.
1. Commit the band-limited feed (circuit, open point 4).
2. Read 0-1 and 1-2 in ngspice, with the moments in `engine/turns/over_884.json`.
3. Pass: finish the engine's turn list, then make ladder P7 final. Fail: see "Next three steps" in the circuit's file.

The limits (.95 and the rest) were set by the previous agent, not by the owner: see RULES.md, section 2.

Known and expected on this branch: presets still use old knob numbers, Clip's old ladder is in, and the browser build is old.
