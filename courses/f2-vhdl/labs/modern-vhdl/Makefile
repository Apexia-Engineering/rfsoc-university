# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# F2 module 15.
#   make facts    every VHDL-2008 feature the lesson shows, checked by GHDL
#   make test     the fixed-point tests on your rtl/fx_mul.vhd
TOP := fx_mul
include ../lab.mk

GHDL_FLAGS := --std=08 --workdir=build/facts

.PHONY: facts
facts:
	mkdir -p build/facts
	$(GHDL) -a $(GHDL_FLAGS) tb/vhdl2008_facts.vhd
	$(GHDL) -e $(GHDL_FLAGS) vhdl2008_facts
	$(GHDL) -r $(GHDL_FLAGS) vhdl2008_facts --assert-level=error | tee build/facts.txt
	grep -q "vhdl2008_facts PASS" build/facts.txt

check: facts
