# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# 110 module 1: say which Python, which machine and which board a shell or a notebook is using.
#   make test     the checks, with made-up environments (CI runs it)
#   make where    the report for this machine

PYTHON ?= python3
export PYTHONDONTWRITEBYTECODE := 1

.PHONY: test where clean

test:
	$(PYTHON) -m pytest -q -p no:cacheprovider tests

where:
	$(PYTHON) where.py

clean:
	rm -rf __pycache__ tests/__pycache__ .pytest_cache
