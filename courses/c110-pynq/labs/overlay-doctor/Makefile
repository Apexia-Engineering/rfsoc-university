# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# 110 module 13: find out why an overlay does not work, cheapest check first.
#   make test                 the checks, on made-up files and made-up registers (CI runs it)
#   make files BIT=x.bit      the two files on disk: needs no board
#   make board BIT=x.bit      the files, what PYNQ loaded, and every DMA (PYNQ image, as root)

PYTHON ?= python3
export PYTHONDONTWRITEBYTECODE := 1

.PHONY: test files board clean

test:
	$(PYTHON) -m pytest -q -p no:cacheprovider tests

files:
	$(PYTHON) doctor.py $(BIT)

board:
	$(PYTHON) doctor.py $(BIT) --board

clean:
	rm -rf __pycache__ tests/__pycache__
