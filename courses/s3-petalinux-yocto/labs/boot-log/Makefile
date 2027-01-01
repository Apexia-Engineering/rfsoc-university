# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# S3 boot log lab (modules 6 and 7). Python only.
#   make read LOG=logs/good.txt    the verdict on one log; use your own capture too
#   make baud                      what one line looks like at the wrong speed
#   make test                      CI runs it

PYTHON ?= python3
LOG    ?= logs/good.txt

.PHONY: read baud test clean

read:
	$(PYTHON) bootlog.py $(LOG)

baud:
	$(PYTHON) baud.py

test:
	$(PYTHON) -m pytest -q tests

clean:
	rm -rf __pycache__ tests/__pycache__ .pytest_cache tests/.pytest_cache
