# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# 120 module 6: the address maps of a whole block design, one per master.
PYTHON ?= python3
.PHONY: test clean
test:
	$(PYTHON) -m pytest -q -p no:cacheprovider tests
clean:
	rm -rf __pycache__ tests/__pycache__ .pytest_cache
