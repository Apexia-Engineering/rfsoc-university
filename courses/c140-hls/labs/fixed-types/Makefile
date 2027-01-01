# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# 140 module 5: number formats that do the rounding and the clamping.
#   make run     print what the test bench prints (SRC=solution for the reference)
#   make modes   every rounding and overflow mode, and what expressions give
# The comparison with F4's RTL needs Icarus Verilog (S1).
include ../lab.mk

RUN = $(PYTHON) -c "import hlslab; d = hlslab.build('tests/x', $(1))(); print(d.stdout, d.stderr, sep='', end=''); raise SystemExit(d.returncode)"

.PHONY: run modes
run:
	@H140_SRC=$(or $(SRC),src) $(call RUN,['kernels.cpp'$(comma) 'tb_types.cpp'])

modes:
	@$(call RUN,['tb_modes.cpp'])

comma := ,
