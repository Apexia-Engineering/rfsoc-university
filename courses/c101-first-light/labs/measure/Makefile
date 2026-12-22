# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# 101 module 8: name the lines in a capture; SNR, THD, SINAD, SFDR, ENOB; dBFS to dBm.
#   make test       the analysis checks (no board; CI runs it)
#   make simulate   the analysis of a simulated capture
#   make board      the analysis of a real capture (PYNQ image, as root)

PYTHON ?= python3

.PHONY: test simulate board clean

test:
	$(PYTHON) -m pytest -q tests

simulate:
	$(PYTHON) measure.py --simulate

board:
	$(PYTHON) measure.py --board

clean:
	rm -rf __pycache__ tests/__pycache__ .pytest_cache tests/.pytest_cache ../first-capture/__pycache__ ../nyquist/__pycache__
