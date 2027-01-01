# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# F7 module 16: the system of the closing lab out of AMD's own blocks.
#   make test                  build the block design, validate it, and check its address map
#   make bitstream             also synthesize, place and route; leaves blocks.bit and blocks.hwh in build/
#   make fake                  run check_blocks.py against stand-ins in Python: no Vivado, no board
#   make test PART=xczu48dr-ffvg1517-2-e BOARD_PART=realdigital.org:rfsoc4x2:part0:1.0
#                              the same for the RFSoC 4x2 (needs its board files and a license)
#   make clean
#
# Run test and bitstream from a shell where Vivado is on the PATH (source settings64.sh, S2).

VIVADO     ?= vivado
PYTHON     ?= python3
PART       ?= xczu1cg-sbva484-1-e
BOARD_PART ?=

export PART BOARD_PART

.PHONY: test bitstream fake clean

test:
	mkdir -p build
	cd build && MODE=check $(VIVADO) -mode batch -nojournal -nolog -source ../build.tcl
	$(PYTHON) ../address-map/address_map.py build/bd.tcl

bitstream:
	mkdir -p build
	cd build && MODE=bitstream $(VIVADO) -mode batch -nojournal -nolog -source ../build.tcl
	$(PYTHON) ../address-map/address_map.py build/bd.tcl

fake:
	$(PYTHON) -m pytest -q tests

clean:
	rm -rf build .Xil .pytest_cache __pycache__ tests/__pycache__
