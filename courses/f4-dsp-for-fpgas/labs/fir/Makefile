# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# F4 module 3: one filter, four structures, the same output to the last bit.
# You write fir_symmetric; the other three are given.
#   make coeffs      design the filter again and rewrite rtl/fir_pkg.vhd and .sv
#   make resources   count slices, LUTs and flip-flops for 16, 32 and 64 taps
#                    (optional; needs: pip install yowasp-yosys)
include ../lab.mk

.PHONY: coeffs resources
coeffs:
	$(PYTHON) coeffs.py --write
resources:
	$(PYTHON) resources.py
