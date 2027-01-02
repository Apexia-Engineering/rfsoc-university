# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# 160 module 2: open a design that HDL Coder generated for an RFSoC, count it and simulate it.
#   make fetch       get the University of Strathclyde's rfsoc_sam at a fixed commit (needs network)
#   make inventory   what is in it: files, lines, multipliers, clock enables
#   make simulate    run its 4096-point FFT against NumPy (GHDL and Verilator, about a minute)
#   make test        check the scripts; also the real design if it has been fetched

PYTHON ?= python3

.PHONY: test fetch inventory simulate clean clean-all

test:
	$(PYTHON) -m pytest -q tests

fetch:
	sh fetch.sh

inventory:
	$(PYTHON) inventory.py

simulate:
	$(PYTHON) simulate.py

clean:
	rm -rf build __pycache__ tests/__pycache__ .pytest_cache tests/.pytest_cache

clean-all: clean
	rm -rf rfsoc_sam
