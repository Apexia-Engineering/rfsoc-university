# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# F4 module 4: decimate by 4 with a quarter of the multipliers.
#   make demo     the filter, and the proof that polyphase gives the same numbers
#   make coeffs   design the filter again and rewrite rtl/pfir_pkg.vhd and .sv
include ../lab.mk

.PHONY: demo coeffs
demo:
	$(PYTHON) polyphase.py
coeffs:
	$(PYTHON) polyphase.py --write
