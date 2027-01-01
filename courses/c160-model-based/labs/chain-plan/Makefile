# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# 160 modules 3 and 5: the rate at every point of a chain, and a check on exported converter Tcl.
#   make test     CI runs it
#   make plan     the capstone's chain on the RFSoC 4x2
#   make check    compare examples/exported.tcl with that plan
#   make alias    one tone outside the band, with and without a decimation filter

PYTHON ?= python3

.PHONY: test plan check alias clean

test:
	$(PYTHON) -m pytest -q tests

plan:
	$(PYTHON) chain_plan.py

check:
	-$(PYTHON) chain_plan.py --tcl examples/exported.tcl

alias:
	$(PYTHON) alias_demo.py

clean:
	rm -rf __pycache__ tests/__pycache__ .pytest_cache tests/.pytest_cache
