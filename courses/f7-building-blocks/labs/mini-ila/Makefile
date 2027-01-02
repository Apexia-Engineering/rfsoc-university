# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# F7 module 13: make a small logic analyzer show what led up to its trigger.
#   make wrongclock   the same pulses, recorded with the right clock and with the wrong one
TOP := mini_ila
include ../lab.mk

.PHONY: wrongclock
wrongclock:
	@$(PYTHON) wrongclock.py
