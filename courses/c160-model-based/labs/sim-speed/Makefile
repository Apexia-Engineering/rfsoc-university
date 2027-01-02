# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# 160 module 3: time the same filter in NumPy, in a Python loop, in Icarus and in Verilator.
#   make bench    the table, in samples per second and as a fraction of 307.2 MSPS
#   make test     a short run that checks the script works (CI runs it)

PYTHON ?= python3

.PHONY: test bench clean

test:
	$(PYTHON) -m pytest -q tests

bench:
	$(PYTHON) bench.py

clean:
	rm -rf build __pycache__ tests/__pycache__ .pytest_cache tests/.pytest_cache
