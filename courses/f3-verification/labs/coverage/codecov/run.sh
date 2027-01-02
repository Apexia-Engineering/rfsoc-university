#!/usr/bin/env bash
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
# Line coverage with Verilator: every line of abs16 runs, every check passes, and the bug is still there.
set -euo pipefail
cd "$(dirname "$0")"
out=../build/codecov
rm -rf "$out"
mkdir -p "$out"
cp abs16.sv tb_abs16.sv main.cpp "$out"
cd "$out"
verilator --cc --exe --build --timing --coverage-line -CFLAGS -O0 -Wno-fatal \
    --top tb_abs16 --Mdir obj -o sim abs16.sv tb_abs16.sv "$PWD/main.cpp" > build.log 2>&1
obj/sim | grep -v finish
verilator_coverage --annotate annotated --annotate-all --annotate-min 1 coverage.dat | grep Total
echo
grep -v "verilator_coverage" annotated/abs16.sv
echo
echo "And one more check, abs(-32768):"
obj/sim +corner | grep FAIL
