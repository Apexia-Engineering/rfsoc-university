# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# 110 module 12: build the spectrum analyzer overlay: the capture overlay of module 9 plus the
# capstone core. Everything but the last edit is the module 9 build.
#   make core        the capstone core's sources, set up to read its tables from files (no Vivado)
#   make project     the block design only
#   make test        the bitstream too: spectrum.bit and spectrum.hwh in build/
#   make clean
# Needs what capture-overlay-vivado needs, and the same RFSOC_PYNQ=.

PYTHON ?= python3
HERE   := $(abspath .)
M9     := $(HERE)/../capture-overlay-vivado
CAP    := $(HERE)/../../../../capstone
CORE   ?= $(HERE)/build/core

# The core can compute its window and twiddle tables from $cos while it is synthesized, and AMD's
# UG901 does not promise that Vivado accepts that. So the tables go in as .mem files. The switch for
# it is set at the top of the two files that need it, and the tables lie beside them, so nothing
# depends on how Vivado hands defines and paths to a block it synthesizes on its own.
TABLED := hann_window fft_stage

.PHONY: test project core clean

test project: core
	$(MAKE) -C $(M9) $@ NAME=spectrum BUILD=$(HERE)/build EDITS="$(M9)/capture.tcl $(HERE)/spectrum.tcl"

core:
	rm -rf $(CORE) && mkdir -p $(CORE)
	cp $(CAP)/rtl/*.sv $(CAP)/rtl/*.v $(CORE)/
	for f in $(TABLED); do { echo '`define SPECTRUM_TABLE_FILES'; cat $(CAP)/rtl/$$f.sv; } > $(CORE)/$$f.sv || exit 1; done
	$(PYTHON) $(CAP)/model/make_tables.py $(CORE)

clean:
	rm -rf build
