# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# F1 module 2: find four wiring mistakes in level_alarm.
#   make floating   run one design with a forgotten input on two simulators
TOP := level_alarm
# bigger() is left empty on purpose, so that one message is switched off for this lab.
VFLAGS := -Wno-PINCONNECTEMPTY
include ../lab.mk

.PHONY: floating
floating:
	@mkdir -p build/floating
	@echo "Icarus Verilog:"
	@iverilog -g2012 -o build/floating/sim.vvp tb/tb_floating.sv && vvp -n build/floating/sim.vvp | grep y=
	@echo "Verilator:"
	@verilator --binary -Wno-fatal -Wno-PINMISSING --top-module tb_floating --Mdir build/floating -o sim \
	  tb/tb_floating.sv > build/floating/build.log && build/floating/sim | grep y=
