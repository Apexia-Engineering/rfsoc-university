# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# Shared targets for the F2 labs. A lab's Makefile sets nothing and includes this.
#   make test       run the tests on your design (the files in rtl/)
#   make compile    only analyze your files with GHDL, so its errors are easy to read
#   make solution   run the same tests on the reference answer in solution/
#   make check      CI: the solution passes, and the untouched starter in rtl/ fails
#   make clean

PYTHON ?= python3
GHDL   ?= ghdl
TOP    ?= $(basename $(notdir $(firstword $(wildcard rtl/*.vhd))))
export PYTHONPATH := $(abspath ..):$(PYTHONPATH)

.PHONY: test compile solution check clean

test:
	F2_SRC=rtl $(PYTHON) -m pytest -q tests

# ghdl -i reads every file and -m analyzes them in dependency order, so the
# first error printed is the first one to fix.
compile:
	@mkdir -p build/compile
	$(GHDL) -i --std=08 --workdir=build/compile rtl/*.vhd
	$(GHDL) -m --std=08 --workdir=build/compile $(TOP)
	@echo "compile: rtl/ analyzes and elaborates cleanly"

solution:
	F2_SRC=solution $(PYTHON) -m pytest -q tests

# A starter that passes its own tests teaches nothing, so CI fails the lab if it does.
check: solution
	@mkdir -p build
	@if [ -d solution ]; then \
	  if F2_SRC=rtl $(PYTHON) -m pytest -q -x tests > build/starter.log 2>&1; then \
	    echo "check: the starter in rtl/ passes its tests, so the exercise proves nothing"; exit 1; \
	  else echo "check: the starter in rtl/ fails, as it should"; fi; \
	fi

clean:
	rm -rf build sim_build results.xml tests/__pycache__ .pytest_cache tests/.pytest_cache
