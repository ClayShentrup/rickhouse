#!/bin/sh
# Builds the two programs of the turn map. Needs a C++20 compiler and the framework's headers: by default ../../../extern/rootstock, the repository's own (git submodule update --init extern/rootstock)
cd "$(dirname "$0")" || exit 1; ROOTSTOCK=${ROOTSTOCK:-../../../extern/rootstock}; [ -d "$ROOTSTOCK/include" ] || { echo "no framework at $ROOTSTOCK: git submodule update --init extern/rootstock"; exit 1; }; CXX=${CXX:-c++}
mkdir -p extern && ln -sfn "$(cd "$ROOTSTOCK" && pwd)" extern/rootstock || exit 1
for n in clipmap gaowave; do $CXX -std=c++20 -O2 -DNDEBUG -DRICKHOUSE_TAPS=1 -ffp-contract=off -I . $n.cpp -o $n || exit 1; done; echo built
