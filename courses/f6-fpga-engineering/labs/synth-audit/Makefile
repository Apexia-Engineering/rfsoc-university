# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# F6 module 7: write a budget, then find two mistakes by comparing it with the netlist.
#   make audit           synthesize and compare with rtl/budget.yaml (add HDL=sv)
#   make test            the budget, the function and the netlist
include ../lab.mk

.PHONY: audit
audit:
	F6_SRC=rtl F6_HDL=$(HDL) $(PYTHON) -c "import f6lab; from pathlib import Path; L = Path('.').resolve(); f6lab.synth([f6lab.source(L, 'gain_stage')], 'gain_stage', f6lab.build_root(L, 'synth'))"
	$(PYTHON) audit.py build/rtl/$(HDL)/synth/gain_stage.json rtl/budget.yaml
