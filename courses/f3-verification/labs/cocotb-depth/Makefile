# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
# F3 module 3. The common targets are described in ../lab.mk. This lab adds:
#   make phases   what a signal reads as just after each cocotb trigger
#   make race     a Verilog testbench whose result depends on a debug print
include ../lab.mk

.PHONY: phases race
phases:
	@$(PYTHON) phases/run.py

race:
	@race/race.sh

# Verilator builds C++, which is slow, so CI runs only the Icarus half of the race.
check: export VERILATOR := 0
check: phases race
