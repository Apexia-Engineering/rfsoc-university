# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# F4 module 3: build the four FIR structures in Vivado and compare slices and timing.
#   make test                                  all four, for the -2 speed grade
#   make test PART=xczu48dr-ffvg1517-1-e       the slower grade (RFSoC parts need a license)
#   make test PERIOD_NS=2.0                    another clock period
#   make test HDL=vhdl                         the VHDL versions
#   make test SYM=rtl                          your fir_symmetric instead of the reference
#
# Run it from a shell where Vivado is on the PATH (source settings64.sh, S2).
# Without an RFSoC license, PART=xczu7ev-ffvc1156-2-e has the same DSP48E2 slices
# and is covered by the free tier.

VIVADO    ?= vivado
PART      ?= xczu48dr-ffvg1517-2-e
PERIOD_NS ?= 1.6
HDL       ?= verilog
SYM       ?= solution

.PHONY: test clean

test:
	mkdir -p build
	cd build && PART=$(PART) PERIOD_NS=$(PERIOD_NS) HDL=$(HDL) SYM=$(SYM) \
	  $(VIVADO) -mode batch -nojournal -nolog -source ../build.tcl

clean:
	rm -rf build .Xil
