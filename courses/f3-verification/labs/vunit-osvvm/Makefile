# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# F3 module 5: the same design as module 1, tested in VHDL with VUnit and OSVVM.
#   make test       your testbench on the good design, with and without stalls
#   make grade      then the seven planted bugs of module 1
#   make solution   grade the reference testbench
#   make check      CI: the reference passes the grade, the starter does not
#   make clean

PYTHON ?= python3

.PHONY: test grade solution check clean

test:
	@$(PYTHON) run.py --output-path build/vunit-tests

grade:
	@$(PYTHON) grade.py

solution:
	@$(PYTHON) grade.py --tb solution

check: solution
	@if $(PYTHON) grade.py --first > build/starter.log 2>&1; then \
	  echo "check: the starter testbench passes the grade, so the exercise proves nothing"; exit 1; \
	elif ! grep -q "good design  *passes" build/starter.log; then \
	  cat build/starter.log; echo "check: the starter testbench does not pass the good design"; exit 1; \
	else echo "check: the starter testbench passes the good design and misses a bug, as it should"; fi

clean:
	@rm -rf build vunit_out __pycache__ */__pycache__ ../__pycache__
