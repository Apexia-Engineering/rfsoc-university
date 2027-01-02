# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# F1 module 3: a leading-one finder to write, and a level meter with two latches to repair.
#   make surprises   four small blocks that fool a simulator (tb/tb_surprises.sv)
TOP := lead_one8
include ../lab.mk

.PHONY: surprises
surprises:
	@mkdir -p build
	iverilog -g2012 -o build/surprises.vvp tb/tb_surprises.sv
	vvp -n build/surprises.vvp
