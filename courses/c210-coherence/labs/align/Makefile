# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# 210 module 7: align 8 or 16 simulated channels and hold them while they warm up.
# Complete work/aligner.py. The hardware in rtl/ is given and checked against the model.
#   python3 align.py                       8 channels, one hour after power-on
#   python3 align.py --channels 16
#   python3 align.py --once                calibrate once, then only watch
#   python3 align.py --ignore-tree         believe the splitter
#   make test-hdl                          only the hardware, in both languages
LINT_EXTRA := -y ../frac-delay/rtl
include ../lab.mk

# The exercise is in Python here, and the HDL is complete.
YOURS := work
LANGS := python

.PHONY: test-hdl
test-hdl:
	C210_SRC=solution $(PYTHON) -m pytest -q tests -k hdl
