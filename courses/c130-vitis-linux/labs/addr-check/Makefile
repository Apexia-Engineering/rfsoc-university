# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# 130 module 4: addresses, faults and linker mistakes, without a board.
PYTHON ?= python3
.PHONY: test clean
test:
	$(PYTHON) -m pytest -q -p no:cacheprovider tests
clean:
	rm -rf __pycache__ tests/__pycache__
