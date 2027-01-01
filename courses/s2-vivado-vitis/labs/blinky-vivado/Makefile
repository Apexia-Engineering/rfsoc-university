# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# S2 module 11: the blinky in Vivado. The design is in ../blinky, where it is simulated.
#   make test                            build it for the RFSoC 4x2, with a bitstream
#   make test HDL=sv                     the same from the SystemVerilog sources
#   make any                             build the core for a small MPSoC (free tier), no bitstream
#   make any PART=xczu7ev-ffvc1156-2-e   or for another part your license covers
#   make program                         load build/blinky_4x2.bit over JTAG
#   make program LOADER=vivado_lab       the same with Vivado Lab Edition
#   make clean
#
# Run it from a shell where the tool is on the PATH (source settings64.sh, module 8).

VIVADO ?= vivado
LOADER ?= $(VIVADO)
HDL    ?= vhdl
BIT    ?= build/blinky_4x2.bit
PART   ?=

.PHONY: test any program clean

test:
	mkdir -p build
	cd build && BOARD=4x2 HDL=$(HDL) PART=$(PART) $(VIVADO) -mode batch -nojournal -source ../build.tcl

any:
	mkdir -p build-any
	cd build-any && BOARD=any HDL=$(HDL) PART=$(PART) $(VIVADO) -mode batch -nojournal -source ../build.tcl

program:
	$(LOADER) -mode batch -nojournal -nolog -source program.tcl -tclargs $(BIT)

clean:
	rm -rf build build-any .Xil
