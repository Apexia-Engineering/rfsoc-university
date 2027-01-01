# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# 220 module 5: two boards as one array. The simulation needs no board.
#   make test    the checks (CI runs them)
#   make run     one line for each way of sharing clocks

PYTHON ?= python3

.PHONY: test run clean

test:
	$(PYTHON) -m pytest -q tests

run:
	$(PYTHON) two_boards.py --all

clean:
	rm -rf __pycache__ ../clocks/__pycache__ tests/__pycache__ .pytest_cache tests/.pytest_cache
