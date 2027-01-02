# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# 150 module 4: CASPER's filter bank, FFT and accumulator as integers, checked against NumPy.
#   make demo       one tone, three shift schedules
#   make test       check your starter/design.py
#   make solution   the same checks on the answer, and the model's own tests
#   make check      CI: everything passes with the solution, and the starter fails

PYTHON ?= python3

.PHONY: demo test solution check clean

demo:
	$(PYTHON) casper_dsp.py

test:
	C150_SRC=starter $(PYTHON) -m pytest -q tests/test_design.py

solution:
	C150_SRC=solution $(PYTHON) -m pytest -q tests

check: solution
	@mkdir -p build
	@if C150_SRC=starter $(PYTHON) -m pytest -q -x tests/test_design.py > build/starter.log 2>&1; then \
	  echo "check: the starter passes its own tests, so the exercise proves nothing"; exit 1; \
	else echo "check: the starter fails, as it should"; fi

clean:
	rm -rf build __pycache__ */__pycache__ .pytest_cache tests/.pytest_cache
