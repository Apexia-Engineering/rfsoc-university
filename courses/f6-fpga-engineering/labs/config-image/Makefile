# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# F6 module 14: read a bitstream's header and work out load times.
#   make test
PYTHON ?= python3

.PHONY: test clean
test:
	$(PYTHON) -m pytest -q tests

clean:
	rm -rf .pytest_cache tests/__pycache__ __pycache__
