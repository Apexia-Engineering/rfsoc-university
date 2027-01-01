# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# F4 module 6: a streaming FFT, one delay line and one butterfly per stage.
# Write the butterfly's two halves in sdf_stage.
#   make demo       the noise of a scaled fixed-point FFT, from fft_model.py
#   make twiddles   write rtl/fft_pkg.vhd and .sv again
include ../lab.mk

.PHONY: demo twiddles
demo:
	$(PYTHON) fft_model.py
twiddles:
	$(PYTHON) fft_model.py --write
