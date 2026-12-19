# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# F2 module 6.
#   make facts    every operator result quoted in the lesson, checked by GHDL
#   make test     the ALU tests on your rtl/alu8.vhd
TOP := alu8
include ../lab.mk

GHDL_FLAGS := --std=08 --workdir=build/facts

.PHONY: facts
facts:
	mkdir -p build/facts
	$(GHDL) -a $(GHDL_FLAGS) tb/operator_facts.vhd
	$(GHDL) -e $(GHDL_FLAGS) operator_facts
	$(GHDL) -r $(GHDL_FLAGS) operator_facts --assert-level=error | tee build/facts.txt
	grep -q "operator_facts PASS" build/facts.txt

check: facts
