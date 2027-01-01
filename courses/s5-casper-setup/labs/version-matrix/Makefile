# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# S5 module 1: which versions do CASPER, AMD and MathWorks all agree on?
#   make test     checks on the lists and the overlap (CI runs it)
#   make matrix   print the comparison

PYTHON ?= python3

.PHONY: test matrix clean

test:
	$(PYTHON) -m pytest -q tests

matrix:
	$(PYTHON) matrix.py

clean:
	rm -rf __pycache__ tests/__pycache__ .pytest_cache tests/.pytest_cache
