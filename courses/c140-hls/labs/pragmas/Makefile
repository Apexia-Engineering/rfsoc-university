# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# 140 module 4: loops with and without pragmas, a broken promise, and the price of registers.
#   make run     print what the test bench prints
#   make cost    rebuild partition_cost.json with Yosys (pip install yowasp-yosys; some minutes)
include ../lab.mk

.PHONY: run cost
run:
	@$(PYTHON) -c "import hlslab; d = hlslab.build('tests/x', ['sums.cpp', 'tb_sums.cpp'])(); print(d.stdout, d.stderr, sep='', end=''); raise SystemExit(d.returncode)"

cost:
	$(PYTHON) partition_cost.py --save
