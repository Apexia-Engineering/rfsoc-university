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
# Module 12 builds on this design: it passes its own NAME, BUILD and one more edit.
BUILD      ?= $(HERE)/build
EDITS      ?= $(HERE)/capture.tcl
# base.tcl looks for its IP in ../../ip, so the copy keeps the same place in the tree.
WORK       := $(BUILD)/boards/RFSoC4x2/base

.PHONY: test project clean

test: project
	cd $(WORK) && $(VIVADO) -mode batch -nojournal -source $(HERE)/bitstream.tcl -tclargs $(NAME)
	cp $(WORK)/$(NAME).bit $(WORK)/$(NAME).hwh $(BUILD)/

project: $(WORK)/base/.$(NAME)

$(WORK)/base/.$(NAME):
	@test -f $(RFSOC_PYNQ)/boards/RFSoC4x2/base/base.tcl || { echo "RFSOC_PYNQ=$(RFSOC_PYNQ) is not a clone of RFSoC-PYNQ"; exit 1; }
	rm -rf $(BUILD)/boards && mkdir -p $(WORK) $(BUILD)/boards/ip
	cp -r $(RFSOC_PYNQ)/boards/RFSoC4x2/base/. $(WORK)/
	cp -r $(RFSOC_PYNQ)/boards/ip/. $(BUILD)/boards/ip/
	$(MAKE) -C $(WORK) board_files block_design
	cd $(WORK) && for t in $(EDITS); do $(VIVADO) -mode batch -nojournal -source $$t || exit 1; done
	touch $@

clean:
	rm -rf build
