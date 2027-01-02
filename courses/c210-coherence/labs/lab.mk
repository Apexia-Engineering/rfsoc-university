# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# Shared targets for the 210 labs. A lab's Makefile sets nothing it does not need and includes this.
# Your files are in work/ (Python) or rtl/ (HDL); the reference answers are in solution/.
#   make test              run the tests on your design
#   make test HDL=vhdl     only the VHDL version, on GHDL       (HDL labs)
#   make test HDL=verilog  only the SystemVerilog version, on Icarus Verilog
#   make solution          run the same tests on the reference answer
#   make check             CI: the solution passes, and the untouched starter fails
#   make lint              Verilator on the SystemVerilog, VSG on the VHDL
#   make clean

PYTHON ?= python3
HDL    ?= all
YOURS  := $(if $(wildcard rtl),rtl,work)
LANGS  := $(if $(wildcard rtl),vhdl verilog,python)
export PYTHONPATH := $(abspath ..):$(PYTHONPATH)
export C210_HDL := $(HDL)

.PHONY: test solution check lint clean

test:
	C210_SRC=$(YOURS) $(PYTHON) -m pytest -q tests

solution:
	C210_SRC=solution $(PYTHON) -m pytest -q tests

# A starter that passes its own tests teaches nothing, so CI fails the lab if it does.
# Labs with no solution/ folder are complete as given: check just runs their tests.
check: solution
	@mkdir -p build
	@if [ -d solution ]; then \
	  for lang in $(LANGS); do \
	    if C210_SRC=$(YOURS) C210_HDL=$$lang $(PYTHON) -m pytest -q -x tests > build/starter-$$lang.log 2>&1; then \
	      echo "check: the $$lang starter passes its tests, so the exercise proves nothing"; exit 1; \
	    else echo "check: the $$lang starter fails, as it should"; fi; \
	  done; \
	fi

# Dropping low bits on purpose is what DSP code does, and starters leave things unused.
lint:
	@for d in rtl solution; do \
	  files=$$(ls rtl/*_pkg.sv 2>/dev/null; ls $$d/*.sv 2>/dev/null | grep -v _pkg.sv); \
	  if ls $$d/*.sv > /dev/null 2>&1; then verilator --lint-only -Wall -Wno-DECLFILENAME -Wno-MULTITOP -Wno-UNUSEDSIGNAL -Wno-UNUSEDPARAM $(LINT_EXTRA) $$files || exit 1; fi; \
	done
	@files=$$(ls rtl/*.vhd solution/*.vhd 2>/dev/null); \
	if [ -n "$$files" ]; then vsg -c ../../../../vsg.yaml -f $$files; fi

clean:
	rm -rf build sim_build results.xml __pycache__ */__pycache__ .pytest_cache tests/.pytest_cache
