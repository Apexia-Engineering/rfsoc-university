# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# 160 module 1: size a filter's fixed-point types from its coefficients, not from a lucky input.
#   make test       the tests on your sizing.py in exercise/
#   make demo       the same filter fed a tone sweep, noise and square data: who overflows?
#   make solution   the tests on the reference answer
#   make check      CI: the solution passes and the untouched exercise fails

PYTHON ?= python3

.PHONY: test demo solution check clean

test:
	LAB_SRC=exercise $(PYTHON) -m pytest -q tests

demo:
	$(PYTHON) real_data.py

solution:
	LAB_SRC=solution $(PYTHON) -m pytest -q tests

check: solution
	@if LAB_SRC=exercise $(PYTHON) -m pytest -q -x tests > /dev/null 2>&1; then \
	  echo "check: the untouched exercise passes its tests, so it proves nothing"; exit 1; \
	else echo "check: the exercise fails until it is filled in, as it should"; fi

clean:
	rm -rf __pycache__ */__pycache__ .pytest_cache tests/.pytest_cache
