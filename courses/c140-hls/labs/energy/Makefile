# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# 140 module 1: the first kernel, in C simulation with g++.
#   make run     print what the test bench prints
include ../lab.mk

.PHONY: run
run:
	@H140_SRC=$(or $(SRC),src) $(PYTHON) -c "import hlslab; d = hlslab.build('tests/x', ['energy.cpp', 'tb_energy.cpp'])(); print(d.stdout, end=''); raise SystemExit(d.returncode)"
