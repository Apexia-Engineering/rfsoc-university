# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# F2 module 1: the three GHDL steps, one at a time.
#   make test     analyze, elaborate and run tb_blinker; it must print PASS
#   make waves    the same run, writing build/tb_blinker.ghw for GTKWave or Surfer
#   make clean

GHDL       ?= ghdl
GHDL_FLAGS := --std=08 --workdir=build

.PHONY: test waves clean

test:
	mkdir -p build
	$(GHDL) -a $(GHDL_FLAGS) rtl/blinker.vhd tb/tb_blinker.vhd
	$(GHDL) -e $(GHDL_FLAGS) tb_blinker
	$(GHDL) -r $(GHDL_FLAGS) tb_blinker --assert-level=error | tee build/run.txt
	grep -q "tb_blinker PASS" build/run.txt

waves: test
	$(GHDL) -r $(GHDL_FLAGS) tb_blinker --wave=build/tb_blinker.ghw

clean:
	rm -rf build *.cf
