# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# 140 module 6: predict the DSP slices, block RAMs and throughput of a kernel. The exercise is
# src/estimate.py. The comparison with F4's RTL needs Icarus Verilog (S1).
#   make measure   rebuild measured.json with Yosys (pip install yowasp-yosys; a few minutes)
include ../lab.mk

.PHONY: measure
measure:
	$(PYTHON) measure.py --save
