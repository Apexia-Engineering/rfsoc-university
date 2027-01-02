# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# S7 modules 1 and 2: connector, balun and level planning for the XM655.
#   make test       the checks (no board; CI runs it)

PYTHON ?= python3

.PHONY: test clean

test:
	$(PYTHON) -m pytest -q tests

clean:
	rm -rf __pycache__ tests/__pycache__ .pytest_cache tests/.pytest_cache
