# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# 140 module 13: four kernels that pass the test bench they came with, and are wrong.
#   make shipped     run that test bench
#   make test        run better tests
include ../lab.mk

.PHONY: shipped
shipped:
	@H140_SRC=$(or $(SRC),src) $(PYTHON) -c "import hlslab; d = hlslab.build('tests/x', ['tb_shipped.cpp'])(); print(d.stdout, end=''); raise SystemExit(d.returncode)"
