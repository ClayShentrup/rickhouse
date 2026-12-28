# the final-law engine whose five decks can stand at different positions: DECKS="a b c d e" (positions); own fresh copy, removed by name
cd ~/rickhouse-eng-work/block || exit 1; D=$(mktemp -d ~/rickhouse-eng-work/block/vsrc.XXXXXX) || exit 1; cp -R ../enggate/source ../enggate/tools ../enggate/extern $D/; F=$D/source/dsp/RickhouseValues.h
for p in CS2B=3.9e-06 CO4=3.3e-07 CPH2=8.2e-07 RPH1=3090.0 RIN4=22100.0 RPHF=604.0 CPG=5e-5 CPD0=5e-5; do grep -q "double ${p%%=*} = " $F || { echo "no ${p%%=*}"; exit 1; }; perl -pi -e "s/(double ${p%%=*} = )[^;]*;/\${1}${p#*=};/" $F; done
python3 newdeck.py $F || exit 1
python3 - $F <<'P'
import sys, re; p = sys.argv[1]; s = open(p).read()
for n in ("RPDX", "RS1X", "RS1AF", "RS1DT", "CS1F"): s, k = re.subn(rf"inline constexpr double {n}\[11\]", f"inline double {n}[11]", s); assert k == 1, n
i = s.rindex("}"); s = s[:i] + '''inline const bool decksSet = [] { if (const char* e = std::getenv("DECKS")) { double q[5]; if (std::sscanf(e, "%lf %lf %lf %lf %lf", q, q + 1, q + 2, q + 3, q + 4) != 5) std::abort(); double* t[5] = {RPDX, RS1X, RS1AF, RS1DT, CS1F}; for (int j = 0; j < 5; ++j) { const double x = q[j]; for (int k = 0; k < 11; ++k) t[j][k] = x; } } return true; }();\n''' + s[i:]
s = s.replace("#pragma once", "#pragma once\n#include <cstdio>\n#include <cstdlib>", 1); open(p, "w").write(s)
P
python3 - $D/source/dsp/Rickhouse.h <<'P' || exit 1
import sys; p = sys.argv[1]; s = open(p).read()
for a in ("n.C(0, 2, 0, v::CMTOP); n.R(0, 1, pot(1 - x, v::kPotMaster)", "n.C(0, 3, 0, v::CMKO); n.R(0, 1, pot(1 - x, v::kPotMaster)"): assert s.count(a) == 1, a; s = s.replace(a, a + " + 511.0")
open(p, "w").write(s)
P
python3 scan/fromtree.py $F ../B18/source/dsp/RickhouseValues.h RL2 CC2 RS2A CS2B RS2B RTQ2A RTQ2B RTQ2W RTQ2V CTQ2 RD2 CST RSTT RSTB RB3F RB3G CMXD CMXR CC4 RL4 || exit 1
python3 scan/lagpatch.py $D/source/dsp/Rickhouse.h 3.3e-9 || exit 1
nice -n 10 clang++ -std=c++20 -O2 -DNDEBUG -ffp-contract=off -DRICKHOUSE_TAPS=1 -I $D/extern $D/tools/rickhouse_cli.cpp -o scan/cliv_b18 2>&1 | grep -E "error" | head; rm -rf "${D:?}"
