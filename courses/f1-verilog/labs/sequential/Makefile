# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# F1 module 4: repair shift3, write period_meter.
#   make race         one pulse through four pairs of registers, on two simulators
#   make warm-reset   what happens when a register is left out of the reset
#   make measure      measure a 1.2288 MHz signal with your period_meter (SRC=solution: with the reference)
TOP := period_meter
SRC ?= rtl
include ../lab.mk

.PHONY: race warm-reset measure
race:
	@mkdir -p build/race
	@echo "Icarus Verilog:"
	@iverilog -g2012 -o build/race/sim.vvp tb/tb_race.sv && vvp -n build/race/sim.vvp | grep -v finish
	@echo "Verilator:"
	@verilator --binary -Wno-fatal --top-module tb_race --Mdir build/race -o sim tb/tb_race.sv > build/race/build.log 2>&1 \
	  && build/race/sim | grep -v finish

warm-reset:
	@mkdir -p build
	@iverilog -g2012 -o build/warm.vvp tb/tb_warm_reset.sv && vvp -n build/warm.vvp | grep -v finish

measure:
	@mkdir -p build
	@iverilog -g2012 -o build/measure.vvp $(SRC)/period_meter.sv tb/tb_measure.sv && vvp -n build/measure.vvp | grep -v finish
