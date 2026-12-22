# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# 101 module 6: a frequency axis and dBFS on a capture, and moving the RF-ADC NCO.
#   make test       the helpers' checks (no board; CI runs it)
#   make simulate   a simulated 1000 MHz capture
#   make board      a real capture on the board this runs on (PYNQ image, as root)

PYTHON ?= python3

.PHONY: test simulate board clean

test:
	$(PYTHON) -m pytest -q tests

simulate:
	$(PYTHON) first_capture.py --simulate

board:
	$(PYTHON) first_capture.py --board

clean:
	rm -rf __pycache__ tests/__pycache__ .pytest_cache tests/.pytest_cache
