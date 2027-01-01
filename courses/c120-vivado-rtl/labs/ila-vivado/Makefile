# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# 120 module 4: the module 3 design with an ILA in it. See ../c120vivado.mk for the targets, and:
#   make capture                     arm the ILA over JTAG, wait for a run, write capture.csv
#   make capture LOADER=vivado_lab   the same with Vivado Lab Edition, no license needed
LAB := ila-capture
LOADER ?= $(VIVADO)
include ../c120vivado.mk

.PHONY: capture
capture:
	$(LOADER) -mode batch -nojournal -nolog -source capture.tcl -tclargs build/bram_share_top.ltx capture.csv
