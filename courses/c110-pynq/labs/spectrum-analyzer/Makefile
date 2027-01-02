# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# 110 module 12: the Python side of the capstone, for the overlay built in spectrum-analyzer-vivado.
#   make test      the driver and the acceptance run on a model of the core, and a simulation of the
#                  RTL chain iq_join -> spectrum_core (no board; CI runs it)
#   make fake      the six acceptance tests on the model
#   make board LAB101=-15.1    the same on an RFSoC 4x2 (PYNQ image, as root). LAB101 is the level
#                  course 101 module 8 measured for 1300 MHz at gain 0.25, in dBFS

PYTHON ?= python3
export PYTHONDONTWRITEBYTECODE := 1

.PHONY: test fake board clean

test:
	$(PYTHON) -m pytest -q -p no:cacheprovider tests

fake:
	$(PYTHON) accept.py --fake

board:
	$(PYTHON) accept.py --board --lab101 $(LAB101)

clean:
	rm -rf build __pycache__ tests/__pycache__
