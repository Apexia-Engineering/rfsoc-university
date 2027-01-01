# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# 140 module 10: a 16-channel polyphase channelizer, against NumPy, bit for bit.
#   make levels MHZ=59.5     the level of every channel for one tone
#   make sweep               which channel answers to which tone
#   make vectors             in.txt and expected.txt for Vitis HLS, in build/vectors
#   SRC=src                  measure your own filters.h and not the reference
include ../lab.mk

MHZ ?= 59.5

.PHONY: levels sweep vectors
levels:
	@H140_SRC=$(or $(SRC),solution) $(PYTHON) measure.py $(MHZ)
sweep:
	@H140_SRC=$(or $(SRC),solution) $(PYTHON) measure.py --sweep
vectors:
	$(PYTHON) model.py --vectors build/vectors
