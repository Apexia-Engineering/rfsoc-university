# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# F2 module 13: a testbench is graded by the bugs it catches.
#   make test       grade your rtl/tb_updown.vhd against the good and broken counters
#   make solution   grade the reference testbench the same way
#   make waves      run your testbench on the good counter, writing build/tb_updown.ghw
#   make check      CI: the reference passes, the starter does not
#   make clean

PYTHON ?= python3
GHDL   ?= ghdl

.PHONY: test solution waves check clean

test:
	$(PYTHON) grade_tb.py rtl/tb_updown.vhd

solution:
	$(PYTHON) grade_tb.py solution/tb_updown.vhd

waves:
	mkdir -p build/waves
	$(GHDL) -a --std=08 --workdir=build/waves dut/updown.vhd rtl/tb_updown.vhd
	$(GHDL) -e --std=08 --workdir=build/waves tb_updown
	$(GHDL) -r --std=08 --workdir=build/waves tb_updown --wave=build/tb_updown.ghw

check: solution
	@if $(PYTHON) grade_tb.py rtl/tb_updown.vhd > /dev/null; then \
	  echo "check: the starter testbench passes the grade, so the exercise proves nothing"; exit 1; \
	else echo "check: the starter testbench fails the grade, as it should"; fi

clean:
	rm -rf build *.cf
