# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# 110 module 12: build the spectrum analyzer overlay: the capture overlay of module 9 plus the
# capstone core. Everything but the last edit is the module 9 build.
#   make project     the block design only
#   make test        the bitstream too: spectrum.bit and spectrum.hwh in build/
#   make clean
# Needs what capture-overlay-vivado needs, and the same RFSOC_PYNQ=.

HERE := $(abspath .)
M9   := $(HERE)/../capture-overlay-vivado

.PHONY: test project clean

test project:
	$(MAKE) -C $(M9) $@ NAME=spectrum BUILD=$(HERE)/build EDITS="$(M9)/capture.tcl $(HERE)/spectrum.tcl"

clean:
	rm -rf build
