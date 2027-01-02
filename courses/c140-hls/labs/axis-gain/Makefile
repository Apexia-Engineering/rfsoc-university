# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# 140 module 3: a stream kernel with a gain register, in C simulation with g++.
#   make run     print what the test bench prints (SRC=solution for the reference)
include ../lab.mk

.PHONY: run
run:
	@H140_SRC=$(or $(SRC),src) $(PYTHON) -c "import hlslab; d = hlslab.build('tests/x', ['gain.cpp', 'tb_gain.cpp'])(); print(d.stdout, d.stderr, sep='', end=''); raise SystemExit(d.returncode)"
