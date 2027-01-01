# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# Shared targets for the F8 labs. A lab's Makefile adds its own and includes this.
#   make test              run the tests on your files in work/
#   make test HDL=vhdl     the same, for the VHDL version (sv, vhdl or both)
#   make solution          run the same tests on the reference answer in solution/
#   make check             CI: the solution passes, and the untouched starter in work/ fails
#   make clean

PYTHON ?= python3
HDL    ?= sv
PYTEST_ARGS ?= -q -p no:cacheprovider --tb=short
# The languages CI runs. Slow labs set one of these to sv.
CHECK_HDL   ?= both
STARTER_HDL ?= both
export HDL
export PYTHON
export PYTHONPATH := $(abspath ..):$(PYTHONPATH)
# One result folder per lab, and no stray bytecode next to your files.
export PYTHONDONTWRITEBYTECODE := 1

.PHONY: test solution check clean

test:
	F8_SRC=work $(PYTHON) -m pytest $(PYTEST_ARGS) tests

solution:
	F8_SRC=solution $(PYTHON) -m pytest $(PYTEST_ARGS) tests

# A starter that passes its own tests teaches nothing, so CI fails the lab if it does.
check:
	HDL=$(CHECK_HDL) F8_SRC=solution $(PYTHON) -m pytest $(PYTEST_ARGS) tests
	@mkdir -p build
	@if [ -d work ]; then \
	  if HDL=$(STARTER_HDL) F8_SRC=work $(PYTHON) -m pytest $(PYTEST_ARGS) tests > build/starter.log 2>&1; then \
	    echo "check: the starter in work/ passes its tests, so the exercise proves nothing"; exit 1; \
	  else echo "check: the starter in work/ fails, as it should"; fi; \
	fi

clean:
	rm -rf build sim_build results.xml __pycache__ */__pycache__ .pytest_cache tests/.pytest_cache $(CLEAN_EXTRA)
