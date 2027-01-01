# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# Shared targets for the 220 HDL labs.
#   make test       run the tests on the files in rtl/
#   make solution   run them on the reference answer in solution/
#   make show       run the tests and print only what they measured (SRC=solution for the answer)
#   make check      CI: the solution passes, and the untouched starter in rtl/ fails
#   make clean

PYTHON ?= python3
export PYTHONPATH := $(abspath ..):$(PYTHONPATH)

.PHONY: test solution show check clean

SRC ?= rtl

test:
	C220_SRC=rtl $(PYTHON) -m pytest -q tests

solution:
	C220_SRC=solution $(PYTHON) -m pytest -q tests

show:
	@C220_SRC=$(SRC) $(PYTHON) -m pytest -q -s tests 2>&1 | sed -n -e 's/.*cocotb\.two_boards  *//p' -e 's/.*\(AssertionError: .*\)/\1/p'

check: solution
	@mkdir -p build
	@if C220_SRC=rtl $(PYTHON) -m pytest -q tests > build/starter.log 2>&1; then \
	  echo "check: the starter in rtl/ passes its tests, so the exercise proves nothing"; exit 1; \
	else echo "check: the starter in rtl/ fails, as it should"; fi

clean:
	rm -rf build sim_build results.xml __pycache__ tests/__pycache__ .pytest_cache tests/.pytest_cache ../__pycache__
