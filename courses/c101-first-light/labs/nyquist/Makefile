# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# 101 module 4: Nyquist zones, aliases, DAC images and calibration modes. No board needed.
#   make test    the calculator's checks (CI runs it)
#   make sweep   the predicted levels for the module's DAC sweep

PYTHON ?= python3

.PHONY: test sweep clean

test:
	$(PYTHON) -m pytest -q tests

sweep:
	$(PYTHON) nyquist.py --sweep

clean:
	rm -rf __pycache__ tests/__pycache__ .pytest_cache tests/.pytest_cache
