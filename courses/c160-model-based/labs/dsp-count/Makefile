# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# 160 module 1: count the DSP slices a data type costs, before a model has hundreds of them.
#   make test     the counts the lesson quotes still hold (Yosys; CI runs it)
#   make table    one multiplier, by input width
#   make fir      one filter, by data type

PYTHON ?= python3

.PHONY: test table fir clean

test:
	$(PYTHON) -m pytest -q tests

table:
	$(PYTHON) count.py --table

fir:
	$(PYTHON) count.py --fir

clean:
	rm -rf build __pycache__ tests/__pycache__ .pytest_cache tests/.pytest_cache
