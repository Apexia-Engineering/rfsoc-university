# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# Shared targets for the F7 labs. A lab's Makefile sets TOP and includes this file.
#
#   make test                 run the tests on your design, the files in rtl/, in both languages
#   make test HDL=vhdl        only VHDL (GHDL)          make test HDL=sv   only SystemVerilog (Icarus)
#   make solution             the same tests on the reference answer in solution/
#   make report               count LUTs, flip-flops, BRAMs and DSPs with Yosys (open tools, not Vivado)
#   make compile              only compile, so the first error is easy to read
#   make check                CI: the solution passes, and the untouched starter in rtl/ fails
#   make clean
#
# A lab with no solution/ folder is a finished example: `make check` then only runs its tests.

PYTHON ?= python3
HDL    ?= both
GHDL   ?= ghdl
TOP    ?= $(basename $(notdir $(firstword $(wildcard rtl/*.vhd rtl/*.sv))))
export PYTHONPATH := $(abspath ..):$(PYTHONPATH)
export F7_HDL     := $(HDL)

.PHONY: test solution report compile check clean

test:
	F7_SRC=rtl $(PYTHON) -m pytest -q tests

solution:
	F7_SRC=solution $(PYTHON) -m pytest -q tests

# Each lab's report.py says which designs to count. Without one there is nothing to report.
report:
	@if [ -f report.py ]; then $(PYTHON) report.py; else echo "this lab has no report.py"; fi

compile:
	@mkdir -p build/compile
	@if [ "$(HDL)" != sv ] && ls rtl/*.vhd >/dev/null 2>&1; then \
	  $(GHDL) -i --std=08 --workdir=build/compile rtl/*.vhd && \
	  $(GHDL) -m --std=08 --workdir=build/compile $(TOP) && echo "compile: VHDL is clean"; fi
	@if [ "$(HDL)" != vhdl ] && ls rtl/*.sv >/dev/null 2>&1; then \
	  iverilog -g2012 -Wall -t null rtl/*.sv && echo "compile: SystemVerilog is clean"; fi

# A starter that passes its own tests teaches nothing, so CI fails the lab if it does.
check:
	@mkdir -p build
	@if [ -d solution ]; then \
	  F7_SRC=solution $(PYTHON) -m pytest -q tests || exit 1; \
	  for h in vhdl sv; do \
	    if F7_HDL=$$h F7_SRC=rtl $(PYTHON) -m pytest -q -x tests > build/starter-$$h.log 2>&1; then \
	      echo "check: the $$h starter in rtl/ passes its tests, so the exercise proves nothing"; exit 1; \
	    else echo "check: the $$h starter in rtl/ fails, as it should"; fi; \
	  done; \
	else F7_SRC=rtl $(PYTHON) -m pytest -q tests; fi

clean:
	rm -rf build sim_build results.xml tests/__pycache__ __pycache__ .pytest_cache tests/.pytest_cache
