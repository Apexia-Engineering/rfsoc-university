# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# 120 modules 11 to 15: the RF design for the RFSoC 4x2, built from Tcl.
#   make test               block design, synthesis, implementation, reports, rf.bit, rf.hwh, rf.xsa
#   make test SRC=rtl       the same with your own axis_capture and dac_player, in Verilog
#   make test SRC=rtl HDL=vhdl     and in VHDL
#   make design             stop at the block design and open it
#   make board IP=...       copy the bitstream and its .hwh to a board that runs PYNQ
#   make clean
# Needs Vivado on the PATH with a license that covers the XCZU48DR, and the board files (S2).

VIVADO ?= vivado
SRC    ?= solution
HDL    ?= v
IP     ?= 192.168.3.1

.PHONY: test design board clean

test:
	rm -rf build && mkdir -p build
	cd build && SRC=$(SRC) HDL=$(HDL) $(VIVADO) -mode batch -nojournal -source ../scripts/build.tcl

design:
	rm -rf build && mkdir -p build
	cd build && SRC=$(SRC) HDL=$(HDL) STOP=design $(VIVADO) -mode gui -source ../scripts/build.tcl

board:
	scp build/rf.bit build/rf.hwh xilinx@$(IP):/home/xilinx/

clean:
	rm -rf build .Xil
