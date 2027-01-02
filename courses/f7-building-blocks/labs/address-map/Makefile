# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# F7 module 9: check address maps in Python, then make an address decoder answer its holes.
TOP := axil_decode
include ../lab.mk

.PHONY: map
map:
	$(PYTHON) address_map.py maps/rfsoc4x2_base.csv
