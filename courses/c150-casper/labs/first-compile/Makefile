# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# 150 module 2: the address map, the timing gate, and two designs that are nearly right.
#   make late       an adder that misses timing passes a million random tests
#   make torn       ten million reads of a running counter
#   make test       check your starter/plan.py
#   make solution   the same checks on the answer, and the models' own tests
#   make check      CI: everything passes with the solution, and the starter fails

PYTHON ?= python3

.PHONY: late torn test solution check clean

late torn:
	$(PYTHON) hardware_models.py $@

test:
	C150_SRC=starter $(PYTHON) -m pytest -q tests/test_plan.py

solution:
	C150_SRC=solution $(PYTHON) -m pytest -q tests

check: solution
	@mkdir -p build
	@if C150_SRC=starter $(PYTHON) -m pytest -q -x tests/test_plan.py > build/starter.log 2>&1; then \
	  echo "check: the starter passes its own tests, so the exercise proves nothing"; exit 1; \
	else echo "check: the starter fails, as it should"; fi

clean:
	rm -rf build __pycache__ */__pycache__ .pytest_cache tests/.pytest_cache
