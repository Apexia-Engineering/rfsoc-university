# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# F6 module 8: two designs that fail timing for opposite reasons.
#   make report DESIGN=peak8          synthesize it and print the worst path
#   make report DESIGN=status_cross   the other one (add HDL=sv for SystemVerilog)
#   make test                         your diagnosis, and both fixes
DESIGN ?= peak8
include ../lab.mk

XDC_peak8        := constraints/peak8.xdc
XDC_status_cross := rtl/status_cross.xdc

.PHONY: report
report:
	F6_SRC=rtl F6_HDL=$(HDL) $(PYTHON) -c "import f6lab; from pathlib import Path; L = Path('.').resolve(); f6lab.synth([f6lab.source(L, '$(DESIGN)')], '$(DESIGN)', f6lab.build_root(L, '$(DESIGN)'))"
	$(PYTHON) ../sta.py build/rtl/$(HDL)/$(DESIGN)/$(DESIGN).json $(XDC_$(DESIGN)) --paths 1 --levels
