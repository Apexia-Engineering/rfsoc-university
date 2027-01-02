# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# F5 module 7: the output of an RF-DAC, drawn step by step and measured. No board needed.
#   make test    the lab's checks (CI runs it)
#   make show    the lesson's two tables

PYTHON ?= python3

.PHONY: test show clean

test:
	$(PYTHON) -m pytest -q tests

show:
	$(PYTHON) dac.py 1800
	$(PYTHON) dac.py 1415.2 --mode mix

clean:
	rm -rf __pycache__ tests/__pycache__ .pytest_cache ../__pycache__
