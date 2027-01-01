# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# 230 module 6: does the packetizer meet the CMAC's clock, and will Vivado make the CMAC?
#   make test                                  both steps, for the 4x2's part
#   make test PART=xczu48dr-ffvg1517-1-e       a 4x2 whose chip is marked -1: slower, so harder
#   make test PART=xczu48dr-fsvg1517-2-e       the ZCU208's part
#   make test PKT=rtl                          your packetizer instead of the reference
#   make test CMAC=0                           timing only, without the CMAC core and its license
#
# Run it from a shell where Vivado is on the PATH (source settings64.sh, S2).
# RFSoC parts need a Vivado license, and the CMAC core needs its own free one.

VIVADO ?= vivado
PART   ?= xczu48dr-ffvg1517-2-e
PKT    ?= solution
CMAC   ?= 1

.PHONY: test clean

test:
	mkdir -p build
	cd build && PART=$(PART) PKT=$(PKT) CMAC=$(CMAC) \
	  $(VIVADO) -mode batch -nojournal -nolog -source ../build.tcl

clean:
	rm -rf build .Xil
