# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# 220 module 1: how many ways can two boards come up? No board needed.
#   make test    the checks (CI runs them)
#   make plan    print the lesson's table

PYTHON ?= python3

.PHONY: test plan clean

test:
	$(PYTHON) -m pytest -q tests

plan:
	$(PYTHON) ref_plan.py

clean:
	rm -rf __pycache__ tests/__pycache__ .pytest_cache tests/.pytest_cache
