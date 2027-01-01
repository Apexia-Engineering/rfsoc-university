# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# 120 module 9: build the block design and ask the IP which stream clock it wants.
#   make test BOARD_FILES=/path/to/RFSoC4x2-BSP/board_files
VIVADO      ?= vivado
BOARD_FILES ?=
.PHONY: test clean
test:
	mkdir -p build
	cd build && $(VIVADO) -mode batch -notrace -source ../scripts/rfdc_4x2.tcl -tclargs $(BOARD_FILES)
clean:
	rm -rf build
