# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# 140 module 12: the Tier 1 capstone in HLS, in C simulation with g++.
#   make accept      the capstone's acceptance tests on the C++ kernel: 5 of 6, and why not 6
#   make vectors     samples.txt and power.txt for Vitis HLS, in build/vectors
# The build for the board is in ../spectrum-hls-vivado.
include ../lab.mk

.PHONY: accept vectors
accept:
	$(PYTHON) csim.py --save build/capture

vectors:
	$(PYTHON) ../../../../capstone/model/spectrum_model.py --avg-log2 1 --vectors build/vectors
