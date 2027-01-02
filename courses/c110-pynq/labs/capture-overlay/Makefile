# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# 110 module 9: everything about the capture overlay that can be tested without Vivado or a board.
#   make test      the RTL in Icarus and GHDL, the driver against a model of the DMA, the order checks
#   make rtl       only the RTL tests
#   make orders    what each sample-order fault does to a tone
#   make queue     a driver that reads the start bit back from the AXI GPIO, and what it gets
#   make cost      LUTs and flip-flops of the packetizer, from Yosys (pip install yowasp-yosys)

PYTHON ?= python3
YOSYS  ?= yowasp-yosys

.PHONY: test rtl orders queue cost clean

test:
	$(PYTHON) -m pytest -q tests

rtl:
	$(PYTHON) -m pytest -q tests/test_rtl.py

orders:
	$(PYTHON) -m rfsocu_capture.samples

queue:
	$(PYTHON) old_packets.py

cost:
	mkdir -p build
	$(YOSYS) -q -p "read_verilog rtl/iq_packetizer.v; synth_xilinx -family xcup -flatten -noiopad -top iq_packetizer; tee -q -o build/cost.txt stat" > build/yosys.log 2>&1
	@cat build/cost.txt

clean:
	rm -rf build results.xml .pytest_cache tests/.pytest_cache *.egg-info dist
	find . -name __pycache__ -prune -exec rm -rf {} +
