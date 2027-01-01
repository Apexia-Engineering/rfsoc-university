# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# Shared targets for the 110 labs. A lab's Makefile includes this.
#   make test       run the tests on your code (the files in starter/)
#   make solution   run the same tests on the reference answer in solution/
#   make check      CI: the solution passes, and the untouched starter fails
#   make clean
# The tests use the fake hardware in labs/fakehw, so no board is needed.

PYTHON ?= python3
LAB_LIB := $(abspath $(dir $(lastword $(MAKEFILE_LIST)))fakehw)
export PYTHONPATH := $(LAB_LIB):$(PYTHONPATH)
export PYTHONDONTWRITEBYTECODE := 1

.PHONY: test solution check clean

test:
	C110_SRC=starter $(PYTHON) -m pytest -q -p no:cacheprovider tests

solution:
	C110_SRC=solution $(PYTHON) -m pytest -q -p no:cacheprovider tests

# A starter that passes its own tests teaches nothing, so CI fails the lab if it does.
check: solution
	@mkdir -p build
	@if C110_SRC=starter $(PYTHON) -m pytest -q -x -p no:cacheprovider tests > build/starter.log 2>&1; then \
	  echo "check: the starter passes its tests, so the exercise proves nothing"; exit 1; \
	else echo "check: the starter fails, as it should"; fi

clean:
	rm -rf build __pycache__ */__pycache__ .pytest_cache
