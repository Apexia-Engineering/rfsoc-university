# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# S3 build lab (modules 3 to 5). Run the steps in order, each in a shell with the right tool sourced.
#   make xsa BOARD_FILES=~/RFSoC4x2-BSP/board_files     Vivado:  build/rfsoc4x2_linux.xsa
#   make sdt                                            Vivado or Vitis:  build/sdt/
#   make petalinux                                      PetaLinux:  build/petalinux/.../images/linux/
#   make edf EDF_TAG=amd-edf-rel-v26.06.1               Yocto, no PetaLinux:  build/edf/
#   make test                                           syntax and the device tree, no AMD tools

BOARD_FILES ?= $(HOME)/RFSoC4x2-BSP/board_files
EDF_TAG     ?= amd-edf-rel-v26.06.1
PYTHON      ?= python3

.PHONY: xsa sdt petalinux edf test clean

xsa:
	@mkdir -p build
	cd build && vivado -mode batch -nojournal -log xsa.log -source ../make_xsa.tcl -tclargs $(BOARD_FILES)

sdt:
	bash make_sdt.sh build/rfsoc4x2_linux.xsa build/sdt

petalinux:
	bash build_petalinux.sh build/sdt build/petalinux

edf:
	bash build_edf.sh build/sdt build/edf $(EDF_TAG)

test:
	bash -n make_sdt.sh
	bash -n build_petalinux.sh
	bash -n build_edf.sh
	@if command -v dtc >/dev/null; then \
	  mkdir -p build && cat test_base.dts board.dtsi | dtc -q -I dts -O dtb -o build/board-test.dtb \
	    && echo "board.dtsi compiles" && $(PYTHON) test_board.py build/board-test.dtb; \
	else echo "dtc is not installed, so board.dtsi was not compiled"; fi

clean:
	rm -rf build
