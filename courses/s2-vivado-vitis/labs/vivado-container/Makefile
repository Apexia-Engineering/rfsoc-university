# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# S2 module 10: a container for Vivado that leaks nothing
#   make check     check the Dockerfile for baked-in licenses and installers
#   make test      test the checker itself (CI runs this)
#   make clean

PYTHON ?= python3

.PHONY: check test clean

check:
	$(PYTHON) check_dockerfile.py Dockerfile

test:
	$(PYTHON) -m pytest -q tests

clean:
	rm -rf tests/__pycache__ __pycache__ .pytest_cache
