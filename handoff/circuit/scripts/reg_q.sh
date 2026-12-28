#!/bin/sh
# The registered runs of Clip's turns in the whole amp. NOT BEFORE the ladder is final and tools/di.py feeds band-limited. The moments (CT_NEAR, share of the chord's period) and peaks belong to the OLD Q2:
# take new ones from the engine's map first. Run in REPO/hardware/verify; each takes hours.
PY=${PY:-python3}; export CT_THREADS=1
CT_NEAR=.9496 $PY -u clip_turn.py whole 2 --deck D --early --check
CT_NEAR=.0046 $PY -u clip_turn.py whole 8 --deck D --check
CT_NEAR=.7915 $PY -u clip_turn.py whole 9 --deck B --check
CT_NEAR=.7789 $PY -u clip_turn.py whole 10 --deck B --check
