# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# 150 module 10: name the first layer that is wrong.
#   make show N=4   the evidence of one case
#   make test       check your diagnose() in starter/
#   make solution   the same tests on the answer in solution/
#   make check      CI: the solution passes, and the starter fails

PYTHON ?= python3
N      ?= 1

.PHONY: show test solution check clean

show:
	$(PYTHON) evidence.py --case $(N)

test:
	C150_SRC=starter $(PYTHON) -m pytest -q tests

solution:
	C150_SRC=solution $(PYTHON) -m pytest -q tests

check: solution
	@mkdir -p build
	@if C150_SRC=starter $(PYTHON) -m pytest -q -x tests > build/starter.log 2>&1; then \
	  echo "check: the starter passes its own tests, so the exercise proves nothing"; exit 1; \
	else echo "check: the starter fails, as it should"; fi

clean:
	rm -rf build __pycache__ */__pycache__ .pytest_cache tests/.pytest_cache
