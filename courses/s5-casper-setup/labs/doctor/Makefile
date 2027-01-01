# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# S5 module 5: find a setup mistake in a second instead of after an hour.
#   make test                                   the checks on pretend setups (CI runs it)
#   make doctor CONFIG=path/to/startsg.local    examine your own

PYTHON ?= python3
CONFIG ?= startsg.local

.PHONY: test doctor clean

test:
	$(PYTHON) -m pytest -q tests

doctor:
	$(PYTHON) casper_doctor.py $(CONFIG)

clean:
	rm -rf __pycache__ tests/__pycache__ .pytest_cache tests/.pytest_cache
