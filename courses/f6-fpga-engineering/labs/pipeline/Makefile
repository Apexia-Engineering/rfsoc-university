# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# F6 module 4: make an eight-input adder fast enough by pipelining it.
#   make test            right answers, then timing at 491.52 MHz (add HDL=sv for SystemVerilog)
#   make report          the slack and the worst path of your version
include ../lab.mk

.PHONY: report
report:
	F6_SRC=rtl F6_HDL=$(HDL) $(PYTHON) -c "import f6lab; from pathlib import Path; L = Path('.').resolve(); f6lab.synth([f6lab.source(L, 'sum8')], 'sum8', f6lab.build_root(L, 'synth'))"
	$(PYTHON) ../sta.py build/rtl/$(HDL)/synth/sum8.json constraints/sum8.xdc --paths 1 --util --levels
