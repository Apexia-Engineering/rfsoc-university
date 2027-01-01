# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# 140 module 13: how long loops take in and out of a DATAFLOW region. A model in Python.
#   make run      the example of the lesson
PYTHON ?= python3

.PHONY: test run clean
test:
	$(PYTHON) -m pytest -q tests
run:
	@$(PYTHON) dataflow_time.py
clean:
	rm -rf __pycache__ tests/__pycache__ .pytest_cache tests/.pytest_cache
