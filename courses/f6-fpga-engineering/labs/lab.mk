# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# Shared targets for the F6 labs. A lab's Makefile sets HDLS and includes this.
#   make test            run the tests on your files in rtl/ (VHDL)
#   make test HDL=sv     the same, for the SystemVerilog version
#   make solution        run the same tests on the reference answer in solution/
#   make check           CI: the solution passes and the untouched starter fails, in every HDL
#   make clean

PYTHON ?= python3
HDLS   ?= vhdl sv
HDL    ?= $(firstword $(HDLS))
export PYTHONPATH := $(abspath ..):$(PYTHONPATH)

.PHONY: test solution check clean

test:
	F6_SRC=rtl F6_HDL=$(HDL) $(PYTHON) -m pytest -q tests

solution:
	F6_SRC=solution F6_HDL=$(HDL) $(PYTHON) -m pytest -q tests

# A starter that passes its own tests teaches nothing, so CI fails the lab if it does.
check:
	@mkdir -p build
	@set -e; for h in $(HDLS); do \
	  F6_SRC=solution F6_HDL=$$h $(PYTHON) -m pytest -q tests; \
	  if [ -d solution ]; then \
	    if F6_SRC=rtl F6_HDL=$$h $(PYTHON) -m pytest -q -x tests > build/starter-$$h.log 2>&1; then \
	      echo "check: the $$h starter in rtl/ passes its tests, so the exercise proves nothing"; exit 1; \
	    else echo "check: the $$h starter in rtl/ fails, as it should"; fi; \
	  fi; \
	done

clean:
	rm -rf build sim_build results.xml tests/__pycache__ __pycache__ .pytest_cache tests/.pytest_cache
