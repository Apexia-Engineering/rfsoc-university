# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# E2 module 5: correlate two inputs of an RFSoC 4x2, and turn a phase slope into a cable length.
#   make test     the script on a simulated bench (CI runs it; no hardware)
#   make demo     every bench setup the lesson shows
#   python3 two_input.py --board --pair a b --mm 100       on the board, as root

PYTHON ?= python3

.PHONY: test demo clean

test:
	$(PYTHON) -m pytest -q tests

demo:
	$(PYTHON) two_input.py --simulate --mm 100
	$(PYTHON) two_input.py --simulate --terminated
	$(PYTHON) two_input.py --simulate --mm 79 --no-filter
	$(PYTHON) two_input.py --simulate --mm 100 --pair a d
	$(PYTHON) two_input.py --simulate --mm 100 --bare-source

clean:
	rm -rf __pycache__ tests/__pycache__ .pytest_cache tests/.pytest_cache
