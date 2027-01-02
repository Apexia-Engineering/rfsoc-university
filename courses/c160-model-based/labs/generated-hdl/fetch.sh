#!/bin/sh
# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# The design is the University of Strathclyde's (BSD 3-Clause, see its LICENSE). It stays in
# this folder on your machine and is not part of this repository.
set -e
cd "$(dirname "$0")"
COMMIT=1d090fe214c4a345207bc86438bd05f7deead7a6
if [ ! -d rfsoc_sam ]; then
  git clone --filter=blob:none --no-checkout https://github.com/strath-sdr/rfsoc_sam.git rfsoc_sam
fi
cd rfsoc_sam
git sparse-checkout set --no-cone /LICENSE /README.md /boards/ip/iprepo/SpectrumAnalyser_v1_1/
git checkout --quiet "$COMMIT"
echo "fetched $(git rev-parse --short HEAD): $(find boards -name '*.vhd' | wc -l | tr -d ' ') VHDL files"
