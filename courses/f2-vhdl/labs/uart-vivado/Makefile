# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# F2 module 17: synthesize, place and route uart_echo, then check timing.
#   make test                  build with the reference receiver, for the default part
#   make test RX=rtl           build with your own rtl/uart_rx.vhd from the uart lab
#   make test PART=xck26-sfvc784-2LV-c   another part (any part your license covers)
#   make clean
#
# Run it from a shell where Vivado is on the PATH (source settings64.sh, S2).

VIVADO ?= vivado
RX     ?= solution
PART   ?= xczu1cg-sbva484-1-e

.PHONY: test clean

test:
	mkdir -p build
	cd build && PART=$(PART) RX=$(RX) $(VIVADO) -mode batch -nojournal -nolog -source ../build.tcl

clean:
	rm -rf build .Xil
