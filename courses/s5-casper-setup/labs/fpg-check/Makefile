# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# S5 module 9: is this .fpg whole, for this chip, and who built it?
#   make test                       the checks on damaged files made on purpose (CI runs it)
#   make check FPG=my_design.fpg    the report on your own file

PYTHON ?= python3
FPG    ?=

.PHONY: test check clean

test:
	$(PYTHON) -m pytest -q tests

check:
	$(PYTHON) fpg_check.py $(FPG)

clean:
	rm -rf __pycache__ tests/__pycache__ .pytest_cache tests/.pytest_cache ../sim-board/__pycache__
