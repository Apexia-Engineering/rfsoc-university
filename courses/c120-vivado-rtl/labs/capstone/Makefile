# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# 120 module 15: the capstone, as far as it goes without a board.
#   make check      registers, driver, and the full-size RTL through the acceptance tests
#   make accept     the same acceptance run, with its report on the screen
include ../rflab.mk

.PHONY: accept
accept:
	$(PYTHON) simulate.py build/rtl-capture
