# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# Shared targets for the course 140 labs. A lab's Makefile sets nothing it does not need
# and includes this.
#   make test       run the tests on your code (the files in src/)
#   make solution   run the same tests on the reference answer in solution/
#   make check      CI: the solution passes, and the untouched starter in src/ fails
#   make headers    fetch AMD's ap_int and ap_fixed headers now (the tests do it for you)
#   make clean
#
# Needs g++ and the Python environment from S1. No Vitis, no license.

PYTHON ?= python3
export PYTHONPATH := $(abspath ..):$(PYTHONPATH)

.PHONY: test solution check headers clean

test:
	H140_SRC=src $(PYTHON) -m pytest -q tests

solution:
	H140_SRC=solution $(PYTHON) -m pytest -q tests

# A starter that passes its own tests teaches nothing, so CI fails the lab if it does.
check: solution
	@mkdir -p build
	@if [ -d solution ]; then \
	  if H140_SRC=src $(PYTHON) -m pytest -q -x tests > build/starter.log 2>&1; then \
	    echo "check: the starter in src/ passes its tests, so the exercise proves nothing"; exit 1; \
	  else echo "check: the starter in src/ fails, as it should"; fi; \
	fi

headers:
	@$(PYTHON) ../get_headers.py

clean:
	rm -rf build __pycache__ tests/__pycache__ .pytest_cache tests/.pytest_cache
