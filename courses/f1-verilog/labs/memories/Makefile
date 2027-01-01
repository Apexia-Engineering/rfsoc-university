# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# F1 module 7: move sample_buffer into block RAM.
#   make map      what your sample_buffer becomes on an UltraScale+ part
#   make styles   the same for seven ways to write a memory (about a minute)
#   make depths   one way of writing it, from 16 to 4096 words
TOP := sample_buffer
include ../lab.mk

.PHONY: map styles depths
map:
	@$(PYTHON) map_report.py

styles:
	@$(PYTHON) map_report.py styles

depths:
	@$(PYTHON) map_report.py depths
