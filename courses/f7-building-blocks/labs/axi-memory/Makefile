# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# F7 module 11: repair an AXI4 burst memory, then measure what latency costs.
#   make sweep   read bandwidth against the number of reads in flight
TOP := axi_mem
include ../lab.mk

.PHONY: sweep
sweep:
	@$(PYTHON) sweep.py
