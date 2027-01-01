#!/usr/bin/env bash
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
# The same failing assertion under three simulators. Who notices? The exit code is what make and CI see.
cd "$(dirname "$0")" || exit 1
out=$PWD/../build/silent
mkdir -p "$out"

show() { printf '%-28s %s\n' "$1" "exit code $2"; sed 's/^/    /' "$out/log"; }

iverilog -g2012 -o "$out/t.vvp" tb_silent.sv
vvp -n "$out/t.vvp" > "$out/log" 2>&1; rc=$?; sed -i '/finish/d' "$out/log"; show "Icarus" $rc
[ $rc = 0 ] || exit 1                                  # the lesson says 0: fail if that changes

if [ "${VERILATOR:-1}" = 1 ]; then
    for flag in "" "--assert"; do
        rm -rf "$out/v"
        # shellcheck disable=SC2086
        verilator --binary --timing $flag -Wno-fatal --Mdir "$out/v" -o t tb_silent.sv > "$out/build.log" 2>&1
        { "$out/v/t" > "$out/log" 2>&1; } 2> /dev/null; rc=$?; sed -i '/finish/d' "$out/log"
        show "Verilator $flag" $rc
    done
fi

ghdl -a --std=08 -fpsl --workdir="$out" tb_silent.vhd && ghdl -e --std=08 --workdir="$out" tb_silent
ghdl -r --std=08 --workdir="$out" tb_silent > "$out/log" 2>&1; show "GHDL" $?
ghdl -r --std=08 --workdir="$out" tb_silent --assert-level=error > "$out/log" 2>&1; rc=$?
show "GHDL --assert-level=error" $rc
[ $rc != 0 ]
