# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# 130 modules 4 and 5: the DMA loopback design.
#   make test     build it: dma_loop_wrapper.bit and dma_loop_wrapper.xsa in build/
#   make clean
# Needs Vivado on the PATH with a license that covers the XCZU48DR, and the board files (S2).
VIVADO ?= vivado
.PHONY: test clean
test:
	rm -rf build && mkdir -p build
	cd build && $(VIVADO) -mode batch -nojournal -source ../build.tcl
clean:
	rm -rf build .Xil
