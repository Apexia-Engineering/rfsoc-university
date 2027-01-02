# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# E1 module 6: a pulse sequence through a cable, on a board or simulated.
#   make sim        the whole lab on the simulated cable (needs the qick package)
#   make test       the judge, and both scripts as far as they go without a board
include ../lab.mk

.PHONY: sim
sim:
	$(PYTHON) loopback_v2.py --sim
