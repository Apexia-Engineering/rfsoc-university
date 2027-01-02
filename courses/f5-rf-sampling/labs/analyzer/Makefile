# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# F5 module 9: a spectrum analyzer in software, with the faults of a real one. No bench needed.
#   make test         the lab's checks (CI runs it)
#   make attenuator   the attenuator test, which tells your circuit's spurs from the instrument's

PYTHON ?= python3

.PHONY: test attenuator clean

test:
	$(PYTHON) -m pytest -q tests

attenuator:
	$(PYTHON) analyzer.py --attenuator-test

clean:
	rm -rf __pycache__ tests/__pycache__ .pytest_cache ../__pycache__
