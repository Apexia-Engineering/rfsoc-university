# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# F6 module 11: slack by hand, and three flip-flops with real delays.
#   make test
#   make sweep           the table in the lesson
PYTHON ?= python3

.PHONY: test sweep clean
test:
	$(PYTHON) -m pytest -q tests

sweep:
	$(PYTHON) sweep.py

clean:
	rm -rf .pytest_cache tests/__pycache__ __pycache__
