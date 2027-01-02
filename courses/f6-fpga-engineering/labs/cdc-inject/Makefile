# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# F6 module 9: clock crossings with random capture injected.
#   make test            your bus_gray and pulse_cross (add HDL=sv for SystemVerilog)
#   make numbers         print what each crossing does, good and bad, as the lesson shows
include ../lab.mk

.PHONY: numbers
numbers:
	@mkdir -p build; rm -f build/numbers.txt
	@F6_NUMBERS=$(abspath build/numbers.txt) F6_SRC=solution F6_HDL=$(HDL) $(PYTHON) -m pytest -q tests > build/numbers.log
	@cat build/numbers.txt
