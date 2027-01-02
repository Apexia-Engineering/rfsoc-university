# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# Shared targets for the C labs of 130 modules 2 to 6. A lab's Makefile includes this.
#   make test       compile your file in app/ for this computer, with AMD's driver, and test it
#   make solution   the same tests on the reference answer in solution/
#   make check      CI: the solution passes and the untouched starter in app/ fails
#   make clean
# The first run downloads AMD's driver sources (1.2 MB). See get_drivers.py in this folder.

PYTHON ?= python3
export PYTHONPATH := $(abspath ../standalone):$(PYTHONPATH)
PYTEST := $(PYTHON) -m pytest -q -p no:cacheprovider

.PHONY: test solution check clean

test:
	C130_SRC=app $(PYTEST) tests

solution:
	C130_SRC=solution $(PYTEST) tests

# A starter that passes its own tests teaches nothing, so CI fails the lab if it does.
check: solution
	@mkdir -p build
	@if C130_SRC=app $(PYTEST) -x tests > build/starter.log 2>&1; then \
	  echo "check: the starter passes its tests, so the exercise proves nothing"; exit 1; \
	else echo "check: the starter fails, as it should"; fi

clean:
	rm -rf build __pycache__ tests/__pycache__ ../standalone/__pycache__ .pytest_cache
