# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# S1 module 2: prove each simulator runs, with the same commands the lesson shows.
#   make test      run hello.vhd on GHDL, hello.v on Icarus and on Verilator,
#                  and check each prints the line the lesson promises
#   make clean
#
# The lesson runs these commands by hand in a scratch folder. Here they run in
# build/ so the lab folder stays clean.

.PHONY: test clean

test:
	mkdir -p build
	cp hello.vhd hello.v build/
	cd build && ghdl -a --std=08 hello.vhd && ghdl -e --std=08 hello && ghdl -r --std=08 hello | tee ghdl.txt
	grep -q "hello.vhd:15:5:@0ms:(report note): GHDL works" build/ghdl.txt
	cd build && iverilog -o hello.vvp hello.v && vvp hello.vvp | tee icarus.txt
	grep -q "^Verilog works" build/icarus.txt
	grep -q "hello.v:7: \$$finish called at 0" build/icarus.txt
	cd build && verilator --binary -Wall hello.v > verilator-build.txt && ./obj_dir/Vhello | tee verilator.txt
	@# Newer Verilator releases add a short simulation report after $$finish,
	@# so only the design's own line is checked here.
	grep -q "^Verilog works" build/verilator.txt
	@echo "hello: all three simulators run"

clean:
	rm -rf build
