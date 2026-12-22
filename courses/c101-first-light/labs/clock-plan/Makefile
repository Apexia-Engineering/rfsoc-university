# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# 101 module 5: check the RFSoC 4x2 clock plan and the SNR its jitter allows. No board needed.
#   make test    the checker's tests (CI runs it)
#   make plan    check the 4x2 plan

PYTHON ?= python3

.PHONY: test plan clean

test:
	$(PYTHON) -m pytest -q tests

plan:
	$(PYTHON) clock_plan.py

clean:
	rm -rf __pycache__ tests/__pycache__ .pytest_cache tests/.pytest_cache
