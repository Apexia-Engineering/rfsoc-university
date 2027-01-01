# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# 160 module 4: a slow calculation in a fast clock domain, simulated with and without its delay.
#   make test       your exercise/slow_sqmag.v: first with no delay, then with a real one
#   make solution   the same on the reference answer
#   make check      CI: the solution passes and the untouched exercise fails

PYTHON ?= python3

.PHONY: test solution check clean

test:
	LAB_SRC=exercise $(PYTHON) -m pytest -q tests

solution:
	LAB_SRC=solution $(PYTHON) -m pytest -q tests

check: solution
	@if LAB_SRC=exercise $(PYTHON) -m pytest -q -x tests > /dev/null 2>&1; then \
	  echo "check: the untouched exercise passes its tests, so it proves nothing"; exit 1; \
	else echo "check: the exercise fails until it is fixed, as it should"; fi

clean:
	rm -rf build __pycache__ tests/__pycache__ .pytest_cache tests/.pytest_cache
