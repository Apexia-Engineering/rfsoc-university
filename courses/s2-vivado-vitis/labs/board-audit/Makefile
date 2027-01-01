# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# S2 module 7: what does a board file make the tools believe?
#   make demo      audit the invented example board
#   make test      test the audit script itself (CI runs this)
#   make clean

PYTHON ?= python3

.PHONY: demo test clean

demo:
	$(PYTHON) board_audit.py tests/example_board/board.xml --pins

test:
	$(PYTHON) -m pytest -q tests

clean:
	rm -rf tests/__pycache__ __pycache__ .pytest_cache
