# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# 140 module 8: oscillator, mixer and filter in HLS C++, against NumPy, bit for bit.
#   make spurs       the oscillator's largest spur for several table sizes
#   make image       the image of a tone, healthy and with a sine that is one sample late
#   make delay       compare the kernel with an ordinary NumPy filter, at every shift
#   make vectors     in.txt and expected.txt for Vitis HLS, in build/vectors
include ../lab.mk

.PHONY: spurs image delay vectors
spurs image delay:
	@H140_SRC=$(or $(SRC),solution) $(PYTHON) measure.py $@

vectors:
	$(PYTHON) tuner_model.py --vectors build/vectors
