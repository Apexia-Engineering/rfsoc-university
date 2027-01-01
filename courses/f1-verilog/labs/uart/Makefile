# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# F1 module 12, the capstone: write uart_rx and fifo_sync, then tests for what the given ones miss.
#   make fifo     only the tests of fifo_sync
#   make rx       only the tests of uart_rx
#   make mutate   plant thirteen bugs, one at a time, and see which the tests catch
#   make baud     how far off the sender's baud rate may be: your receiver against the calculation
TOP := uart_fifo
include ../lab.mk

.PHONY: fifo rx mutate mutate-solution baud
fifo:
	@PYTEST_ADDOPTS="-k fifo_sync" $(MAKE) --no-print-directory test

rx:
	@PYTEST_ADDOPTS="-k uart_rx" $(MAKE) --no-print-directory test

mutate:
	@$(PYTHON) mutate.py

mutate-solution:
	@$(PYTHON) mutate.py --solution

baud:
	@$(PYTHON) baud_sweep.py --rtl

check: mutate-solution
