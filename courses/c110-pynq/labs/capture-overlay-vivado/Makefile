# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# 110 module 9: build the capture overlay from the RFSoC 4x2 base design.
#   make project     copy the base design, build its block design, and change channel 21
#   make test        the same, then the bitstream: capture.bit and capture.hwh in build/
#   make clean
#
# Needs the Vivado version named at the top of base.tcl, with a license that covers the XCZU48DR,
# and a clone of https://github.com/Xilinx/RFSoC-PYNQ at the release on your SD card:
#   make test RFSOC_PYNQ=~/RFSoC-PYNQ

VIVADO     ?= vivado
RFSOC_PYNQ ?= $(HOME)/RFSoC-PYNQ
NAME       ?= capture
HERE       := $(abspath .)
# base.tcl looks for its IP in ../../ip, so the copy keeps the same place in the tree.
WORK       := $(HERE)/build/boards/RFSoC4x2/base

.PHONY: test project clean

test: project
	cd $(WORK) && $(VIVADO) -mode batch -nojournal -source $(HERE)/bitstream.tcl -tclargs $(NAME)
	cp $(WORK)/$(NAME).bit $(WORK)/$(NAME).hwh build/

project: $(WORK)/base/.$(NAME)

$(WORK)/base/.$(NAME):
	@test -f $(RFSOC_PYNQ)/boards/RFSoC4x2/base/base.tcl || { echo "RFSOC_PYNQ=$(RFSOC_PYNQ) is not a clone of RFSoC-PYNQ"; exit 1; }
	rm -rf build && mkdir -p $(WORK) build/boards/ip
	cp -r $(RFSOC_PYNQ)/boards/RFSoC4x2/base/. $(WORK)/
	cp -r $(RFSOC_PYNQ)/boards/ip/. build/boards/ip/
	$(MAKE) -C $(WORK) board_files block_design
	cd $(WORK) && $(VIVADO) -mode batch -nojournal -source $(HERE)/capture.tcl
	touch $@

clean:
	rm -rf build
