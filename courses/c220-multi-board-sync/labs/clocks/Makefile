# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# 220 modules 1 and 3: clock errors, Allan deviation and GPS discipline. No board needed.
#   make test    the checks (CI runs them)
#   make gpsdo   print the comparison in module 3

PYTHON ?= python3

.PHONY: test gpsdo clean

test:
	$(PYTHON) -m pytest -q tests

gpsdo:
	$(PYTHON) clocks.py --gpsdo

clean:
	rm -rf __pycache__ tests/__pycache__ .pytest_cache tests/.pytest_cache
