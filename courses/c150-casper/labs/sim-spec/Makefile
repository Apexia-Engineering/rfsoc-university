# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# 150 module 3: casperfpga's calls on a simulated 2048-channel spectrometer.
#   make watch      start it, and see what the counters do
#   make fpg        write the practice design file and describe it
#   make test       check your starter/control.py
#   make solution   the same checks on the answer, and the board's own tests
#   make check      CI: everything passes with the solution, and the starter fails

PYTHON ?= python3

.PHONY: watch fpg test solution check clean

watch:
	$(PYTHON) watch.py
	$(PYTHON) watch.py --then 4096

fpg:
	$(PYTHON) fpg.py --make build/sim_spec.fpg
	$(PYTHON) fpg.py build/sim_spec.fpg

test:
	C150_SRC=starter $(PYTHON) -m pytest -q tests/test_control.py

solution:
	C150_SRC=solution $(PYTHON) -m pytest -q tests

check: solution
	@mkdir -p build
	@if C150_SRC=starter $(PYTHON) -m pytest -q -x tests/test_control.py > build/starter.log 2>&1; then \
	  echo "check: the starter passes its own tests, so the exercise proves nothing"; exit 1; \
	else echo "check: the starter fails, as it should"; fi

clean:
	rm -rf build __pycache__ */__pycache__ .pytest_cache tests/.pytest_cache
