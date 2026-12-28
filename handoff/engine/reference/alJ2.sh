# after_loud, quick tier, on the GENERATED engine (~/rickhouse-eng, committed netlist): the run that counts for J2. alJ2.sh NAME SPEC
export AMP_REFS=$HOME/amp-coord/refs OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1; W=$HOME/rickhouse-eng-work; T=$HOME/rickhouse-eng; PY=$HOME/hanwell-work/venv/bin/python; cd $T
$PY -W ignore $W/suite-stepped/amp_sanity.py --stamp $T/build/rickhouse_cli --spec $2 && $PY -W ignore -u $W/suite-stepped/amp_sanity.py $2 --cli $T/build/rickhouse_cli --tier quick --only after_loud --jobs 1 > $W/runs/after_loud_$1.txt 2>&1
