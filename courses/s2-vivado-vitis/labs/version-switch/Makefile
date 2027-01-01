# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# S2 module 9: one version of the tools per shell
#   make list      list the AMD tools installed on this machine
#   make test      test the script against a pretend install (CI runs this)
#   make clean

PYTHON ?= python3

.PHONY: list test clean

list:
	bash -c "source ./amdtools.sh; amdtools"

test:
	$(PYTHON) -m pytest -q tests

clean:
	rm -rf tests/__pycache__ __pycache__ .pytest_cache
