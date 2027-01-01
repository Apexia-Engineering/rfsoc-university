# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# 140 module 5: a design that passes C simulation and stops for good in hardware.
#   make csim             C simulation: streams without a limit
#   make fifo             the same processes with real FIFOs, as deep as remove_mean.h says
#   make fifo DEPTH=32    another depth for the stream `late`
include ../lab.mk

RUN = $(PYTHON) -c "import sys, hlslab; d = hlslab.build('tests/x', ['remove_mean.cpp', 'tb_mean.cpp'], $(1))($(2)); print(d.stdout, d.stderr, sep='', end=''); raise SystemExit(d.returncode)"

.PHONY: csim fifo
csim:
	@H140_SRC=$(or $(SRC),src) $(call RUN,{},)

fifo:
	@H140_SRC=$(or $(SRC),src) $(call RUN,{'STREAM_BOUNDED': True},$(DEPTH))
