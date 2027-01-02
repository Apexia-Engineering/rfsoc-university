# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# 140 module 11: eight complex samples per clock, and whether a kernel keeps up.
#   make lines TONE=420 LO=400     the lines that come out for one tone (SRC=src: your own lanes.h)
#   make rates                     four kernels behind a converter that cannot wait
#   make vectors                   in.txt and expected.txt for Vitis HLS, in build/vectors
include ../lab.mk

TONE ?= 420
LO   ?= 400

.PHONY: lines rates vectors
lines:
	@H140_SRC=$(or $(SRC),solution) $(PYTHON) measure.py --tone $(TONE) --lo $(LO)
rates:
	@$(PYTHON) rates.py
vectors:
	$(PYTHON) model.py --vectors build/vectors
