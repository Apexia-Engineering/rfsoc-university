#!/usr/bin/env bash
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
# One design, one testbench, and a result that depends on the simulator and on a debug print.
set -euo pipefail
cd "$(dirname "$0")"
out=../build/race
mkdir -p "$out"

icarus() {
    iverilog -g2012 -s tb_race -o "$out/race.vvp" "$@" count_ones.sv tb_race.sv
    vvp -n "$out/race.vvp" | grep expected
}
verilate() {
    rm -rf "$out/v"
    verilator --binary --timing -Wno-BLKSEQ -Wno-fatal --top tb_race --Mdir "$out/v" -o race "$@" count_ones.sv tb_race.sv > "$out/v.log" 2>&1
    "$out/v/race" | grep expected
}

echo "Icarus, as written          $(icarus)"
echo "Icarus, one debug line      $(icarus -DPRINT)"
echo "Icarus, d driven with <=    $(icarus -DFIXED)"
echo "Icarus, <= and debug line   $(icarus -DFIXED -DPRINT)"
if [ "${VERILATOR:-1}" = 1 ] && command -v verilator > /dev/null; then
    echo "Verilator, as written       $(verilate)"
    echo "Verilator, d driven with <= $(verilate -DFIXED)"
fi
# CI: the fixed testbench is right, and the racy one is wrong on Icarus.
[[ "$(icarus -DFIXED)" == PASS* && "$(icarus)" == FAIL* ]]
