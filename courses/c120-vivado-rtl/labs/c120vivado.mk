# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# Shared targets for the Vivado labs of 120 modules 1 to 5. A lab's Makefile sets LAB, the name of
# the simulation lab whose HDL it builds, and includes this.
#   make test              build it from nothing, then let gate.py decide
#   make test HDL=sv       the same from the SystemVerilog sources
#   make gui               build the project only, and open it in the Vivado window
#   make board IP=...      copy the bitstream, its .hwh and sw/ to a board that runs PYNQ
#   make clean
#
# Run it from a shell where Vivado is on the PATH (S2, settings64.sh).

VIVADO ?= vivado
PYTHON ?= python3
HDL    ?= vhdl
GATE   ?= ../first-build/solution/gate.py
IP     ?= 192.168.3.1
EXPECT ?= ../$(LAB)/expect.json

.PHONY: test gui board clean

test:
	rm -rf build && mkdir -p build
	cd build && HDL=$(HDL) $(VIVADO) -mode batch -nojournal -source ../build.tcl
	$(PYTHON) $(GATE) build/numbers.json --expect $(EXPECT)

gui:
	rm -rf build-gui && mkdir -p build-gui
	cd build-gui && HDL=$(HDL) STOP=project $(VIVADO) -mode gui -source ../build.tcl

board:
	scp build/*_top.bit build/*_top.hwh $(wildcard sw/*.py) xilinx@$(IP):/home/xilinx/

clean:
	rm -rf build build-gui .Xil
