# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# F6 module 13: one design, five constraint files. Needs Yosys (pip install yowasp-yosys).
#   make test
#   make compare         the table in the lesson
PYTHON ?= python3

.PHONY: test compare clean
test:
	$(PYTHON) -m pytest -q tests

compare:
	$(PYTHON) compare.py

clean:
	rm -rf build .pytest_cache tests/__pycache__ __pycache__
