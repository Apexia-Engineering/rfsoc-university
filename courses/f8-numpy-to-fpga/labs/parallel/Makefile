# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# F8 module 6: one filter, five architectures, the same outputs.
#   make test        check your work/fir_par4 and the four versions the lab gives you
#   make clocks      print samples, latency and clocks per output for each version
#   make resources   count DSP slices, LUTs and flip-flops with Yosys, if you have it
STARTER_HDL := sv
include ../lab.mk

.PHONY: clocks resources

clocks: test
	@$(PYTHON) -c "import json,glob;[print(f'{p[6:-8]:11}', json.load(open(p))) for p in sorted(glob.glob('build/*-sv.json'))]"

resources:
	$(PYTHON) resources.py
