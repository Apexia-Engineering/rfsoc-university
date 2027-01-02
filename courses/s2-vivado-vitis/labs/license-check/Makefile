# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# S2 module 4: what does this license file do, and on which machine?
#   make host      list this machine's host IDs
#   make test      test the checker itself (CI runs this)
#   make clean

PYTHON ?= python3

.PHONY: host test clean

host:
	$(PYTHON) license_check.py --host

test:
	$(PYTHON) -m pytest -q tests

clean:
	rm -rf tests/__pycache__ __pycache__ .pytest_cache
