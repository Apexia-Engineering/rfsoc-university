# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# 150 module 9: the Tier 1 capstone built from CASPER blocks, judged by the shared acceptance tests.
#   make test       every fault must fail its own test, and the healthy design none
#   make accept     the six tests on simulated data
#   make board HOST=192.168.2.140 LAB101=-19.7    collect and judge data from a board

PYTHON ?= python3
HOST   ?= 192.168.2.140
LAB101 ?=

.PHONY: test accept board clean

test:
	$(PYTHON) -m pytest -q tests

accept:
	$(PYTHON) casper_spectrum.py --simulate build/demo

board:
	$(PYTHON) casper_spectrum.py --board $(HOST) --lab101 $(LAB101) --out build/board

clean:
	rm -rf build __pycache__ tests/__pycache__ ../spectrometer/__pycache__ .pytest_cache tests/.pytest_cache
