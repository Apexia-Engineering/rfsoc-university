# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# 120 module 9: the numbers behind the RF Data Converter IP's settings.
PYTHON ?= python3
.PHONY: test clean
test:
	$(PYTHON) -m pytest -q -p no:cacheprovider tests
clean:
	rm -rf __pycache__ tests/__pycache__ .pytest_cache
