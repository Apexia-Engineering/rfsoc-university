# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# S2 module 5: which chip is this bitstream for?
#   make info BIT=path/to/design.bit WANT=xczu48dr
#   make test      test the reader itself (CI runs this)
#   make clean

PYTHON ?= python3
BIT    ?= design.bit
WANT   ?= xczu48dr

.PHONY: info test clean

info:
	$(PYTHON) bit_info.py $(BIT) --want $(WANT)

test:
	$(PYTHON) -m pytest -q tests

clean:
	rm -rf tests/__pycache__ __pycache__ .pytest_cache
