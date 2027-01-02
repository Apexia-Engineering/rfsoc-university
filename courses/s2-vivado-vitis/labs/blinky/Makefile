# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# S2 module 11: everything about the blinky that needs no Vivado.
#   make test     simulate it in both languages, check the constraints, dry-run the Tcl scripts
#   make clean

PYTHON ?= python3

.PHONY: test clean

test:
	$(PYTHON) -m pytest -q tests

clean:
	rm -rf build tests/__pycache__ .pytest_cache tests/*.result.xml
