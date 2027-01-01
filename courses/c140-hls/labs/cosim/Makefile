# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# 140 module 7: co-simulation with open tools, and a test bench that has to learn to say no.
#   make cosim      your test bench against the good RTL and the three broken ones
#   make lint       Verilator on the hand-written RTL
# Needs g++ and Icarus Verilog (S1).
include ../lab.mk

.PHONY: cosim lint
cosim:
	$(PYTHON) cosim.py --all -v

lint:
	verilator --lint-only -Wall rtl/energy.v
