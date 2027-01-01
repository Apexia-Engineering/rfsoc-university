# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# 201 module 1: tiles that start at random, and what multi-tile sync does about it.
#   make test    the checks (no board; CI runs it)
#   make demo    the five runs the lessons show

PYTHON ?= python3

.PHONY: test demo clean

test:
	$(PYTHON) -m pytest -q tests

demo:
	$(PYTHON) mts_model.py
	$(PYTHON) mts_model.py --mts
	$(PYTHON) mts_model.py --mts --target 104 --boots 500
	$(PYTHON) mts_model.py --mts --arrival 1660 --boots 500
	$(PYTHON) mts_model.py --mts --sysref 8 --boots 6

clean:
	rm -rf __pycache__ tests/__pycache__ .pytest_cache tests/.pytest_cache ../skew/__pycache__
