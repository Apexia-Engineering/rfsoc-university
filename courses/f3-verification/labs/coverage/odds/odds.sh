#!/usr/bin/env bash
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
# The same random test with 200 different seeds. How many of them find a bug that one input in 65,536 shows?
set -euo pipefail
cd "$(dirname "$0")"
n=${N:-10000}
out=../build/odds
mkdir -p "$out"
iverilog -g2012 -s tb_odds -o "$out/odds.vvp" ../codecov/abs16.sv tb_odds.sv
for seed in $(seq 1 200); do vvp -n "$out/odds.vvp" "+n=$n" "+seed=$seed" | grep seed; done > "$out/odds.log"
head -4 "$out/odds.log"
echo "..."
echo "200 seeds of $n vectors: $(grep -c FAIL "$out/odds.log") found the bug, $(grep -c PASS "$out/odds.log") passed"
