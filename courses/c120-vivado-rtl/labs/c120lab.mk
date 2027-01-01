# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# Shared targets for the simulation labs of 120 modules 1 to 5. A lab's Makefile includes this.
#   make test            test your files (VHDL)          make test HDL=sv   the SystemVerilog version
#   make solution        the same tests on the reference answer in solution/
#   make check           CI: the solution passes and the untouched starter fails, in both languages
#   make clean

PYTHON ?= python3
HDLS   ?= vhdl sv
HDL    ?= $(firstword $(HDLS))
export PYTHONPATH := $(abspath ..):$(PYTHONPATH)
PYTEST := $(PYTHON) -m pytest -q -p no:cacheprovider

.PHONY: test solution check clean

test:
	C120_SRC=rtl C120_HDL=$(HDL) $(PYTEST) tests

solution:
	C120_SRC=solution C120_HDL=$(HDL) $(PYTEST) tests

# A starter that passes its own tests teaches nothing, so CI fails the lab if it does.
check:
	@mkdir -p build
	@set -e; for h in $(HDLS); do \
	  C120_SRC=solution C120_HDL=$$h $(PYTEST) tests; \
	  if C120_SRC=rtl C120_HDL=$$h $(PYTEST) -x tests > build/starter-$$h.log 2>&1; then \
	    echo "check: the $$h starter passes its tests, so the exercise proves nothing"; exit 1; \
	  else echo "check: the $$h starter fails, as it should"; fi; \
	done

clean:
	rm -rf build sim_build results.xml __pycache__ */__pycache__ .pytest_cache
