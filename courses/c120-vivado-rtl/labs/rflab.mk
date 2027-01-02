# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# Shared targets for the labs of 120 modules 11 to 16. A lab's Makefile includes this file.
#   make test                 run the tests on your files in rtl/
#   make test HDL=vhdl        VHDL only (GHDL)        HDL=v   Verilog only (Icarus)
#   make solution             the same tests on the reference answer in solution/
#   make check                CI: the solution passes, and the untouched starter fails
#   make clean
# A lab without a solution/ folder is a finished example: `make check` only runs its tests.

PYTHON ?= python3
HDL    ?= both
export PYTHONPATH := $(abspath $(dir $(lastword $(MAKEFILE_LIST)))):$(PYTHONPATH)
export RFLAB_HDL  := $(HDL)

.PHONY: test solution check clean

test:
	RFLAB_SRC=rtl $(PYTHON) -m pytest -q -p no:cacheprovider tests

solution:
	RFLAB_SRC=solution $(PYTHON) -m pytest -q -p no:cacheprovider tests

# A starter that passes its own tests teaches nothing, so CI fails the lab if it does.
check:
	@mkdir -p build
	@if [ -d solution ]; then \
	  RFLAB_SRC=solution $(PYTHON) -m pytest -q -p no:cacheprovider tests || exit 1; \
	  for h in $$(ls solution | sed -n 's/.*\.//p' | sort -u | sed 's/vhd/vhdl/'); do \
	    if RFLAB_HDL=$$h RFLAB_SRC=rtl $(PYTHON) -m pytest -q -x -p no:cacheprovider tests > build/starter-$$h.log 2>&1; then \
	      echo "check: the $$h starter in rtl/ passes its tests, so the exercise proves nothing"; exit 1; \
	    else echo "check: the $$h starter in rtl/ fails, as it should"; fi; \
	  done; \
	else RFLAB_SRC=rtl $(PYTHON) -m pytest -q -p no:cacheprovider tests; fi

clean:
	rm -rf build sim_build results.xml __pycache__ */__pycache__ .pytest_cache
