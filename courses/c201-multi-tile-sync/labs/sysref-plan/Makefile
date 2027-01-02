# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# 201 module 2: is a SYSREF frequency legal, and which rule does it break?
#   make test    the checks (no board; CI runs it)
#   make demo    the 4x2 plan, and the same plan with a 10 MHz SYSREF

PYTHON ?= python3

.PHONY: test demo clean

test:
	$(PYTHON) -m pytest -q tests

demo:
	$(PYTHON) sysref_plan.py --vco 2457.6
	-$(PYTHON) sysref_plan.py --sysref 10

clean:
	rm -rf __pycache__ tests/__pycache__ .pytest_cache tests/.pytest_cache
