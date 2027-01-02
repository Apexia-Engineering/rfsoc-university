# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# 110 module 10: an overlay as a Python package.
#   make test      the lookup order, the checker, and the module 9 package
#   make check     check ../capture-overlay as it is now
#   make wheel     build its wheel into dist/ and check that (needs setuptools, or a network)

PYTHON ?= python3

.PHONY: test check wheel clean

test:
	$(PYTHON) -m pytest -q -rs tests

check:
	$(PYTHON) check_package.py ../capture-overlay

wheel:
	$(PYTHON) -m pip wheel --no-deps -w dist ../capture-overlay
	$(PYTHON) check_package.py dist/*.whl

clean:
	rm -rf dist build __pycache__ tests/__pycache__ .pytest_cache tests/.pytest_cache
