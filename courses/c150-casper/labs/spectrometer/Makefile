# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# 150 module 7: CASPER's tutorial spectrometer as a fixed-point model, with the host code.
#   make test       the checks (no board; CI runs them)
#   make run        the complex design on the model
#   make board HOST=192.168.2.140    the same host code on a board that runs CASPER's design

PYTHON ?= python3
HOST   ?= 192.168.2.140

.PHONY: test run board clean

test:
	$(PYTHON) -m pytest -q tests

run:
	$(PYTHON) spectrometer.py

board:
	$(PYTHON) spectrometer.py --board $(HOST) --acc-len 262144

clean:
	rm -rf __pycache__ tests/__pycache__ .pytest_cache tests/.pytest_cache
