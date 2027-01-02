# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# 120 module 13: cut a long path between registers, without changing what the block does.
#   make levels     the longest path of your version, in cells (Yosys)
#   make vivado     both versions placed and routed at 307.2 and 491.52 MHz (needs Vivado)
include ../rflab.mk

.PHONY: levels vivado
levels:
	$(PYTHON) levels.py

vivado:
	@mkdir -p build
	cd build && vivado -mode batch -nojournal -source ../timing.tcl
