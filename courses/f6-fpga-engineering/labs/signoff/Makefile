# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# F6 module 16: a build's facts in, a verdict out.
#   make test
PYTHON ?= python3

.PHONY: test clean
test:
	$(PYTHON) -m pytest -q tests

clean:
	rm -rf .pytest_cache tests/__pycache__ __pycache__
