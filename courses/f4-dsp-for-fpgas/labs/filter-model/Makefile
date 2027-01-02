# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# F4 module 8: design a filter, quantize it, freeze the test vectors, and write the bit-true model.
#   make table     the spec against coefficient word length
#   make freeze    rebuild vectors/ (only when the design changes on purpose)
include ../lab.mk

.PHONY: table freeze
table:
	$(PYTHON) design_fir.py

freeze:
	$(PYTHON) design_fir.py --freeze
