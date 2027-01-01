# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# F7 module 12: turn a one-clock event into an interrupt nobody can miss. reset_sync is complete.
TOP := irq_ctrl
include ../lab.mk

# axil_bus comes from the stream-dma lab, so to compile without running, use this target
# instead of `make compile`.
.PHONY: syntax
syntax:
	@mkdir -p build/compile
	@$(GHDL) -i --std=08 --workdir=build/compile ../stream-dma/rtl/axil_bus.vhd rtl/*.vhd
	@$(GHDL) -m --std=08 --workdir=build/compile $(TOP) && echo "syntax: VHDL is clean"
	@iverilog -g2012 -Wall -t null ../stream-dma/rtl/axil_bus.sv rtl/*.sv && echo "syntax: SystemVerilog is clean"
