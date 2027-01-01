# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# S7 module 3: ask the RF Data Converter Evaluation Tool's board software for its status.
#   make test       the checks (no board; CI runs it)
#   make board      the status of a real board at 169.254.10.2

PYTHON ?= python3

.PHONY: test board clean

test:
	$(PYTHON) -m pytest -q tests

board:
	$(PYTHON) rftool_client.py

clean:
	rm -rf __pycache__ tests/__pycache__ .pytest_cache tests/.pytest_cache
