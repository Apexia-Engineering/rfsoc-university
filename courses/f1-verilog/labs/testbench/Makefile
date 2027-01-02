# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# F1 module 9: a testbench is graded by the bugs it catches.
#   make test       grade your rtl/tb_avg4.sv with the correct design and eight broken ones
#   make run        run your testbench once, on the correct design, and show everything it prints
#   make waves      the same, and keep a waveform in build/tb_avg4.fst
#   make coverage   which lines of avg4 your testbench ran (Verilator)
#   make solution   grade the reference testbench the same way
#   make check      CI: the reference passes and runs on Verilator too; the starter does not pass
#   make clean

PYTHON ?= python3
TB     ?= rtl/tb_avg4.sv
VBUILD  = verilator --cc --exe --build --timing -Wno-fatal -CFLAGS -O0 --timescale 1ns/1ps --top-module tb_avg4 -o sim

.PHONY: test run waves coverage solution check clean

test:
	@$(PYTHON) grade_tb.py rtl/tb_avg4.sv

solution:
	@$(PYTHON) grade_tb.py solution/tb_avg4.sv

run:
	@mkdir -p build
	iverilog -g2012 -s tb_avg4 -o build/run.vvp dut/avg4.sv $(TB)
	vvp -n build/run.vvp

waves:
	@mkdir -p build
	@printf 'module dump;\n  initial begin\n    $$dumpfile("build/tb_avg4.fst");\n    $$dumpvars(0, tb_avg4);\n  end\nendmodule\n' > build/dump.sv
	iverilog -g2012 -s tb_avg4 -s dump -o build/waves.vvp dut/avg4.sv $(TB) build/dump.sv
	vvp -n build/waves.vvp -fst

coverage:
	@mkdir -p build/coverage
	@$(VBUILD) --coverage --Mdir build/coverage dut/avg4.sv $(TB) $(CURDIR)/coverage/main.cpp > build/coverage/build.log || { cat build/coverage/build.log; exit 1; }
	@cd build/coverage && ./sim
	@verilator_coverage --annotate-min 1 --annotate-all --annotate build/coverage/annotated build/coverage/coverage.dat
	@sed -n '/^ *module avg4/,$$p' build/coverage/annotated/avg4.sv

check: solution
	@mkdir -p build/verilator
	@$(VBUILD) --coverage --Mdir build/verilator dut/avg4.sv solution/tb_avg4.sv $(CURDIR)/coverage/main.cpp > build/verilator/build.log || { cat build/verilator/build.log; exit 1; }
	@cd build/verilator && ./sim
	@if $(PYTHON) grade_tb.py rtl/tb_avg4.sv > build/starter.log; then \
	  echo "check: the starter testbench passes the grade, so the exercise proves nothing"; exit 1; \
	else echo "check: the starter testbench fails the grade, as it should"; fi

clean:
	rm -rf build
