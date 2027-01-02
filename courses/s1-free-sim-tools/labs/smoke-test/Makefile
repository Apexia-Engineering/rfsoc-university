# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# S1 smoke test. Every RFSoC University lab answers `make test` (CI runs it).
#   make test      the cocotb tests on GHDL and Icarus, then the VHDL testbench
#   make vhdl-tb   only the self-checking VHDL testbench, with a waveform
#   make waves     the VHDL testbench again, writing GHW, VCD and FST (S1 module 3)
#   WAVES=1 make cocotb   the cocotb tests, writing tests/counter.ghw and build/icarus/counter.fst
#   make clean

GHDL       ?= ghdl
GHDL_FLAGS := --std=08 --workdir=build/ghdl-tb
PYTHON     ?= python3

.PHONY: test cocotb vhdl-tb waves clean

test: cocotb vhdl-tb

cocotb:
	$(PYTHON) -m pytest -q tests

vhdl-tb:
	mkdir -p build/ghdl-tb
	$(GHDL) -a $(GHDL_FLAGS) rtl/counter.vhd tb/tb_counter.vhd
	$(GHDL) -e $(GHDL_FLAGS) tb_counter
	$(GHDL) -r $(GHDL_FLAGS) tb_counter --assert-level=error --wave=build/tb_counter.ghw | tee build/vhdl-tb.txt
	@# Lesson 8 and the landing page quote this exact line. If it moves, update both.
	grep -q "tb/tb_counter.vhd:78:5:@226ns:(report note): tb_counter PASS" build/vhdl-tb.txt

# One waveform format per run: GHDL 4.1 crashes when --wave and --fst are in the same run.
waves:
	mkdir -p build/ghdl-tb
	$(GHDL) -a $(GHDL_FLAGS) rtl/counter.vhd tb/tb_counter.vhd
	$(GHDL) -e $(GHDL_FLAGS) tb_counter
	$(GHDL) -r $(GHDL_FLAGS) tb_counter --assert-level=error --wave=build/tb_counter.ghw
	$(GHDL) -r $(GHDL_FLAGS) tb_counter --assert-level=error --vcd=build/tb_counter.vcd
	$(GHDL) -r $(GHDL_FLAGS) tb_counter --assert-level=error --fst=build/tb_counter.fst
	@ls -l build/tb_counter.*

clean:
	rm -rf build sim_build results.xml tests/*.result.xml tests/*.ghw tests/__pycache__ .pytest_cache tests/.pytest_cache
