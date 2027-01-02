# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# S6 module 2: check a MATLAB and Vivado pair before you install 100 GB.
#   make test     the checks on the table and the script (no MATLAB; CI runs it)
#   make table    print the table
#   make search   look for one pair that suits both HDL Coder and Model Composer

PYTHON ?= python3

.PHONY: test table search clean

test:
	$(PYTHON) -m pytest -q tests

table:
	$(PYTHON) pairs.py --table

search:
	$(PYTHON) pairs.py --search

clean:
	rm -rf __pycache__ tests/__pycache__ .pytest_cache tests/.pytest_cache
