# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# F7 module 14: count the overhead of Ethernet, then count bit errors.
#   make table   goodput against packet size, from your work/ethernet.py
#   make prbs    PRBS-31 over a link with errors
include ../pylab.mk

.PHONY: table prbs
table:
	@$(PYTHON) table.py

prbs:
	@$(PYTHON) prbs.py
