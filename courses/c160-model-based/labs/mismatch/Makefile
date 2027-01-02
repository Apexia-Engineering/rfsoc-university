# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# 160 module 6: name a mismatch before you hunt for it.
#   make test       the tests on your exercise/diagnose.py
#   make cases      print ten mismatches and what the reference says about each
#   make solution   the tests on the reference answer
#   make check      CI: the solution passes and the untouched exercise fails

PYTHON ?= python3

.PHONY: test cases solution check clean

test:
	LAB_SRC=exercise $(PYTHON) -m pytest -q tests

cases:
	PYTHONPATH=solution $(PYTHON) cases.py

solution:
	LAB_SRC=solution $(PYTHON) -m pytest -q tests

check: solution
	@if LAB_SRC=exercise $(PYTHON) -m pytest -q -x tests > /dev/null 2>&1; then \
	  echo "check: the untouched exercise passes its tests, so it proves nothing"; exit 1; \
	else echo "check: the exercise fails until it is filled in, as it should"; fi

clean:
	rm -rf __pycache__ */__pycache__ .pytest_cache tests/.pytest_cache
