# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# 220 module 4: two-way time transfer, from software PTP to White Rabbit. No board needed.
#   make test    the checks (CI runs them)
#   make table   print the lesson's table

PYTHON ?= python3

.PHONY: test table clean

test:
	$(PYTHON) -m pytest -q tests

table:
	$(PYTHON) two_way.py

clean:
	rm -rf __pycache__ tests/__pycache__ .pytest_cache tests/.pytest_cache
