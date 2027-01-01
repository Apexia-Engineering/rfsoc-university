# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# 130 module 1: read a hardware export before you build software on it.
#   make check XSA=path/to/design.xsa
PYTHON ?= python3
.PHONY: test check clean
test:
	$(PYTHON) -m pytest -q -p no:cacheprovider tests
check:
	$(PYTHON) xsa_check.py $(XSA)

clean:
	rm -rf __pycache__ tests/__pycache__
