# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# S1 module 5: style checking with VSG and linting with Verilator.
#   make vsg       report style problems in rtl/messy.vhd
#   make fix       let VSG rewrite rtl/messy.vhd in place (git restore it to start over)
#   make lint      lint rtl/lint_me.v with Verilator
#   make test      what CI runs: proves VSG can fix messy.vhd and Verilator catches the bug
#   make clean

VSG       ?= vsg
VERILATOR ?= verilator
GHDL      ?= ghdl
STYLE     := ../../../../vsg.yaml

.PHONY: vsg fix lint test clean

vsg:
	$(VSG) -c $(STYLE) -f rtl/messy.vhd

fix:
	$(VSG) -c $(STYLE) -f rtl/messy.vhd --fix

lint:
	$(VERILATOR) --lint-only -Wall rtl/lint_me.v

# CI works on a copy, so the lesson's messy file stays messy.
test:
	mkdir -p build
	cp rtl/messy.vhd build/messy.vhd
	! $(VSG) -c $(STYLE) -f build/messy.vhd > build/vsg-before.txt
	$(VSG) -c $(STYLE) -f build/messy.vhd --fix > build/vsg-fix.txt
	$(VSG) -c $(STYLE) -f build/messy.vhd > build/vsg-after.txt
	$(GHDL) -a --std=08 --workdir=build build/messy.vhd
	! $(VERILATOR) --lint-only -Wall rtl/lint_me.v 2> build/lint.txt
	grep -q "Warning-WIDTHTRUNC" build/lint.txt
	@echo "lint-and-style: VSG fixed messy.vhd, it still compiles, and Verilator caught the dropped carry"

clean:
	rm -rf build
