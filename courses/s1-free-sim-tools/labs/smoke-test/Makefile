# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# S1 smoke test. Every RFSoC University lab answers `make test` (CI runs it).
#   make test      the cocotb tests on GHDL and Icarus, then the VHDL testbench
#   make vhdl-tb   only the self-checking VHDL testbench, with a waveform
#   make clean

GHDL       ?= ghdl
GHDL_FLAGS := --std=08 --workdir=build/ghdl-tb
PYTHON     ?= python3

.PHONY: test cocotb vhdl-tb clean

test: cocotb vhdl-tb

cocotb:
	$(PYTHON) -m pytest -q tests

vhdl-tb:
	mkdir -p build/ghdl-tb
	$(GHDL) -a $(GHDL_FLAGS) rtl/counter.vhd tb/tb_counter.vhd
	$(GHDL) -e $(GHDL_FLAGS) tb_counter
	$(GHDL) -r $(GHDL_FLAGS) tb_counter --assert-level=error --wave=build/tb_counter.ghw

clean:
	rm -rf build sim_build results.xml tests/*.result.xml tests/__pycache__ .pytest_cache tests/.pytest_cache
