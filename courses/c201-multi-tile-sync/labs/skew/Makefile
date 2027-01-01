# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# 201 module 4: the delay between two channels, and how far to trust it.
#   make test    the checks (no board; CI runs it)
#   make demo    one sample of skew, then one fabric word with a wire pair swapped

PYTHON ?= python3

.PHONY: test demo clean

test:
	$(PYTHON) -m pytest -q tests

demo:
	$(PYTHON) skew.py --simulate
	$(PYTHON) skew.py --simulate --skew 8 --invert --cable 12

clean:
	rm -rf __pycache__ tests/__pycache__ .pytest_cache tests/.pytest_cache
