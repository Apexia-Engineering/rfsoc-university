#!/usr/bin/env bash
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
# XSA to system device tree.   make_sdt.sh <design.xsa> <output folder>
# sdtgen comes with Vivado and Vitis: source settings64.sh first.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
xsa=$(realpath "$1") out=$2
command -v sdtgen >/dev/null || { echo "sdtgen is not on PATH: source Vivado's settings64.sh"; exit 1; }
rm -rf "$out"
sdtgen -xsa "$xsa" -dir "$out" -user_dts "$here/board.dtsi"
test -s "$out/system-top.dts" || { echo "no system-top.dts in $out: read the messages above"; exit 1; }
ls -l "$out"
