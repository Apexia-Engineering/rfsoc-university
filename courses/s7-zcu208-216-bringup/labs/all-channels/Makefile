# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# S7 module 6: one tone into every ADC channel, and a verdict on the levels.
#   make test       the checks (no board; CI runs it)
#   make simulate   a healthy pretend board
#   make board      the ZCU208 this runs on (PYNQ, as root)

PYTHON ?= python3

.PHONY: test simulate board clean

test:
	$(PYTHON) -m pytest -q tests

simulate:
	$(PYTHON) all_channels.py --simulate

board:
	$(PYTHON) all_channels.py --board

clean:
	rm -rf __pycache__ tests/__pycache__ .pytest_cache tests/.pytest_cache
