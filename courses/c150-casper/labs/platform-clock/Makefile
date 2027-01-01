# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# 150 module 1: the clock the platform block really gives you.
#   make demo    three clocks from the 4x2's 122.88 MHz
#   make test    against values recorded from CASPER's own code (and the code itself, if MLIB_DEVEL_PATH is set)

PYTHON ?= python3

.PHONY: demo test clean

demo:
	-$(PYTHON) clockplan.py 245.76
	-$(PYTHON) clockplan.py 250
	-$(PYTHON) clockplan.py --rate 4915.2 --decimate 2 --per-clock 8

test:
	$(PYTHON) -m pytest -q tests

clean:
	rm -rf __pycache__ tests/__pycache__ .pytest_cache tests/.pytest_cache
