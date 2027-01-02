#!/usr/bin/env bash
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
# The same failing assertion under three simulators. Who notices? The exit code is what make and CI see.
cd "$(dirname "$0")" || exit 1
out=$PWD/../build/silent
mkdir -p "$out"

show() { printf '%-36s %s\n' "$1" "exit code $2"; grep -v finish "$out/log" | sed 's/^/    /'; }

iverilog -g2012 -o "$out/t.vvp" tb_silent.sv
vvp -n "$out/t.vvp" > "$out/log" 2>&1; rc=$?; show "Icarus" $rc
[ $rc = 0 ] || exit 1                                  # the lesson says 0: fail if that changes

if [ "${VERILATOR:-1}" = 1 ]; then
    for flag in "" "--assert"; do
        rm -rf "$out/v"
        # shellcheck disable=SC2086
        verilator --binary --timing $flag -Wno-fatal --Mdir "$out/v" -o t tb_silent.sv > "$out/build.log" 2>&1
        { "$out/v/t" > "$out/log" 2>&1; } 2> /dev/null; rc=$?
        show "Verilator $flag" $rc
    done
fi

ghdl_run() {                                            # the same flags for every step: which one counts depends on the build of GHDL
    local label=$1 psl=$2 level=$3
    rm -f "$out"/*.cf
    # shellcheck disable=SC2086
    { ghdl -a --std=08 $psl --workdir="$out" tb_silent.vhd && ghdl -e --std=08 $psl --workdir="$out" tb_silent; } || exit 1
    # shellcheck disable=SC2086
    ghdl -r --std=08 $psl --workdir="$out" tb_silent $level > "$out/log" 2>&1; rc=$?
    show "$label" $rc
}
ghdl_run "GHDL" "" ""
ghdl_run "GHDL -fpsl" "-fpsl" ""
ghdl_run "GHDL -fpsl, --assert-level=error" "-fpsl" "--assert-level=error"
[ $rc != 0 ]
