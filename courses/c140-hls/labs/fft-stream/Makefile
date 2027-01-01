# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# 140 module 9: a streaming FFT, its power and its average, against the golden model.
#   make compare                 kernel, golden model and NumPy, three ways, in dB
#   make compare TWIDDLES=12     the same with shorter twiddles
#   make vectors                 samples.txt and power.txt for Vitis HLS, in build/vectors
include ../lab.mk

TWIDDLES ?= 18
MODEL    := ../../../../capstone/model/spectrum_model.py

.PHONY: compare vectors
compare:
	@H140_SRC=$(or $(SRC),solution) $(PYTHON) compare.py --twiddle-bits $(TWIDDLES)

vectors:
	$(PYTHON) $(MODEL) --avg-log2 1 --vectors build/vectors
