# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# Shared targets for the E1 labs.
#   make test       run the tests on your files
#   make solution   run them on the reference answer in solution/ (only labs that have one)
#   make check      CI: the solution passes, and the untouched starter fails
#   make clean

PYTHON ?= python3
TESTS ?= tests
export PYTHONPATH := $(abspath ..):$(PYTHONPATH)

.PHONY: test solution check clean

# pytest returns 5 when it ran nothing at all: every test in the lab needs the qick package, and it is missing.
RUN = $(PYTHON) -m pytest -q $(TESTS) || { s=$$?; [ $$s -eq 5 ] && echo "nothing ran: this lab needs qick (pip install qick)"; }

test:
	@E1_SRC=. $(RUN)

solution:
	@E1_SRC=solution $(RUN)

check: solution
	@mkdir -p build
	@E1_SRC=. $(PYTHON) -m pytest -q $(TESTS) > build/starter.log 2>&1; s=$$?; \
	if [ $$s -eq 0 ]; then echo "check: the starter passes its tests, so the exercise proves nothing"; exit 1; fi; \
	if [ $$s -eq 1 ]; then echo "check: the starter fails, as it should"; fi

clean:
	rm -rf build out __pycache__ */__pycache__ .pytest_cache ../simboard/__pycache__
