# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# F7 module 1: data rates and a device budget, in Python.
PYTHON ?= python3
.PHONY: test clean
test:
	PYTHONPATH=. $(PYTHON) -m pytest -q tests
clean:
	rm -rf tests/__pycache__ __pycache__ .pytest_cache
