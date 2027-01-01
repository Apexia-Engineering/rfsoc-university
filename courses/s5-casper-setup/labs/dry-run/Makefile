# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# S5 module 5: prove your clone and your Python environment before you open MATLAB.
#   make test     checks that need no CASPER clone (CI runs it)
#   make dry-run  the real thing, after: source startsg startsg.local

PYTHON ?= python3

.PHONY: test dry-run clean

test:
	$(PYTHON) -m pytest -q tests

dry-run:
	python dryrun.py

clean:
	rm -rf build __pycache__ tests/__pycache__ .pytest_cache tests/.pytest_cache
