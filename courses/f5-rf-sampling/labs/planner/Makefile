# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# F5 module 6: a frequency planner for one RF-ADC. Pure Python, no NumPy, no board.
#   make test    the lab's checks (CI runs it)
#   make plan    the worked example in the lesson

PYTHON ?= python3

.PHONY: test plan clean

test:
	$(PYTHON) -m pytest -q tests

plan:
	$(PYTHON) planner.py --band 3400 3600
	$(PYTHON) planner.py --band 3400 3600 --search

clean:
	rm -rf __pycache__ tests/__pycache__ .pytest_cache ../__pycache__
