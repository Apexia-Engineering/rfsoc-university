# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# S2 module 8: the few lines of a Vivado log that matter
#   make demo      triage the three practice logs
#   make test      test the triage script itself (CI runs this)
#   make clean

PYTHON ?= python3

.PHONY: demo test clean

demo:
	@for f in tests/*.log.txt; do echo "== $$f"; $(PYTHON) vivado_triage.py $$f; done; true

test:
	$(PYTHON) -m pytest -q tests

clean:
	rm -rf tests/__pycache__ __pycache__ .pytest_cache
