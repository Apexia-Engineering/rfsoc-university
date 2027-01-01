# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# F6 module 12: finish bit_align, and work out input and output delays.
#   make test            your design (add HDL=sv for SystemVerilog)
#   make eye             slide the clock across one bit and print where it works
include ../lab.mk

.PHONY: eye
eye:
	@mkdir -p build; rm -f build/numbers.txt
	@F6_NUMBERS=$(abspath build/numbers.txt) F6_SRC=solution F6_HDL=$(HDL) $(PYTHON) -m pytest -q tests -k eye > build/eye.log
	@cat build/numbers.txt
