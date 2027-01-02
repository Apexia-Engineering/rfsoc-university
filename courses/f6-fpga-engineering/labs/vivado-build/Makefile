# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# F6: the Vivado side of the course. Run it from a shell where Vivado is on the
# PATH (source settings64.sh, course S2).
#   make test      modules 1, 2, 7 and 8: build peak_meter and judge every stage
#   make sim       module 3: behavioral simulation with the Vivado simulator
#   make gates     module 3: the same testbench on the synthesized netlist (after make test)
#   make clkwiz    modules 5 and 6: a clocking wizard made from Tcl
#   make clean
# Variables: HDL=vhdl or sv, PART=..., XDC=..., FIN and FOUT in MHz.

VIVADO ?= vivado
PART   ?= xczu1cg-sbva484-1-e
HDL    ?= vhdl
FLOW   := $(abspath ../flow)
TB     := $(FLOW)/tb/tb_peak_meter.sv
RUN     = cd build && PART=$(PART) HDL=$(HDL) $(VIVADO) -mode batch -nojournal -log vivado.log -source

.PHONY: test sim gates clkwiz clean

test:
	mkdir -p build
	$(RUN) ../scripts/build.tcl

sim:
	mkdir -p build/sim
ifeq ($(HDL),sv)
	cd build/sim && xvlog -sv $(FLOW)/rtl/peak_meter.sv
else
	cd build/sim && xvhdl -2008 $(FLOW)/rtl/peak_meter.vhd
endif
	cd build/sim && xvlog -sv $(TB)
	cd build/sim && xelab -debug typical -timescale 1ns/1ps -s rtl tb_peak_meter
	cd build/sim && xsim rtl -runall | tee rtl.log
	grep -q "^PASS" build/sim/rtl.log

gates:
	$(RUN) ../scripts/gates.tcl
	mkdir -p build/gates
	cd build/gates && xvlog ../peak_meter_funcsim.v && xvlog -sv $(TB)
	cd build/gates && xvlog $$(dirname $$(dirname $$(command -v $(VIVADO))))/data/verilog/src/glbl.v
	cd build/gates && xelab -debug typical -timescale 1ns/1ps -L unisims_ver -s gates tb_peak_meter glbl
	cd build/gates && xsim gates -runall | tee gates.log
	grep -q "^PASS" build/gates/gates.log

clkwiz:
	mkdir -p build
	$(RUN) ../scripts/clk_wiz.tcl

clean:
	rm -rf build .Xil
