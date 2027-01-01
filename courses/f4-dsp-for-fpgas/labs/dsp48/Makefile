# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# F4 module 2: balance the pipeline of a multiply-accumulate shaped like a DSP48E2.
#   make packing   ask Yosys which registers land inside the DSP slice
#                  (optional; needs: pip install yowasp-yosys)
include ../lab.mk

.PHONY: packing
packing:
	$(PYTHON) packing.py
