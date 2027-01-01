# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# Shared targets for the F4 labs. A lab's Makefile sets nothing it does not need and includes this.
#   make test              run the tests on your design (the files in rtl/), in both languages
#   make test HDL=vhdl     only the VHDL version, on GHDL
#   make test HDL=verilog  only the SystemVerilog version, on Icarus Verilog
#   make solution          run the same tests on the reference answer in solution/
#   make check             CI: the solution passes, and the untouched starter in rtl/ fails
#   make lint              Verilator on the SystemVerilog, VSG on the VHDL
#   make clean

PYTHON ?= python3
HDL    ?= all
export PYTHONPATH := $(abspath ..):$(PYTHONPATH)
export F4_HDL := $(HDL)

.PHONY: test solution check lint clean

test:
	F4_SRC=rtl $(PYTHON) -m pytest -q tests

solution:
	F4_SRC=solution $(PYTHON) -m pytest -q tests

# A starter that passes its own tests teaches nothing, so CI fails the lab if it does,
# in either language.
check: solution
	@mkdir -p build
	@if [ -d solution ]; then \
	  for hdl in vhdl verilog; do \
	    if F4_SRC=rtl F4_HDL=$$hdl $(PYTHON) -m pytest -q -x tests > build/starter-$$hdl.log 2>&1; then \
	      echo "check: the $$hdl starter in rtl/ passes its tests, so the exercise proves nothing"; exit 1; \
	    else echo "check: the $$hdl starter in rtl/ fails, as it should"; fi; \
	  done; \
	fi

# Dropping low bits on purpose is what DSP code does, and starters leave things unused.
lint:
	@for d in rtl solution; do \
	  [ -d $$d ] && ls rtl/*.sv > /dev/null 2>&1 || continue; \
	  files=$$(ls rtl/*_pkg.sv 2>/dev/null); \
	  for f in $$(ls rtl/*.sv | grep -v '_pkg\.sv$$'); do \
	    alt=$$d/$$(basename $$f); [ -f $$alt ] && files="$$files $$alt" || files="$$files $$f"; \
	  done; \
	  verilator --lint-only -Wall -Wno-DECLFILENAME -Wno-MULTITOP -Wno-UNUSEDSIGNAL -Wno-UNUSEDPARAM $$files || exit 1; \
	done
	@files=$$(ls rtl/*.vhd solution/*.vhd 2>/dev/null); \
	if [ -n "$$files" ]; then vsg -c ../../../../vsg.yaml -f $$files; fi

clean:
	rm -rf build sim_build results.xml tests/__pycache__ __pycache__ .pytest_cache tests/.pytest_cache
