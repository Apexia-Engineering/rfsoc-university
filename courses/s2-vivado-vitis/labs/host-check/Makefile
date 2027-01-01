# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# S2 module 1: is this machine ready for Vivado and Vitis?
#   make check     look at this machine
#   make test      test the checker itself (CI runs this)
#   make clean

PYTHON ?= python3

.PHONY: check test clean

check:
	$(PYTHON) host_check.py

test:
	$(PYTHON) -m pytest -q tests

clean:
	rm -rf tests/__pycache__ __pycache__ .pytest_cache
