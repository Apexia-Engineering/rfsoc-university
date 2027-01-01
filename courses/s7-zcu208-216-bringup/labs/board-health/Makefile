# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# S7 module 4: temperatures, tile states and locks.
#   make test       the checks (no board; CI runs it)
#   make board      the check on the board this runs on (ZCU208 or ZCU216 with PYNQ, as root)

PYTHON ?= python3

.PHONY: test board clean

test:
	$(PYTHON) -m pytest -q tests

board:
	$(PYTHON) health.py --tiles

clean:
	rm -rf __pycache__ tests/__pycache__ .pytest_cache tests/.pytest_cache
