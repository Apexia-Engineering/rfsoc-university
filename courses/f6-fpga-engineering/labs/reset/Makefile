# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# F6 module 15: write a reset synchronizer.
#   make test            your design (add HDL=sv for SystemVerilog)
#   make styles          three ways to write a reset, and what each one connects
#   make wakeup          data without a reset, as a simulator sees it
include ../lab.mk

.PHONY: styles wakeup
styles:
	$(PYTHON) cells.py

wakeup:
	@mkdir -p build
	@iverilog -g2012 -s tb_wakeup -o build/wakeup.vvp styles/split.sv styles/tb_wakeup.sv
	@vvp -n build/wakeup.vvp
