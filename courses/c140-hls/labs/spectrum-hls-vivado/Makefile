# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# 140 module 12: the HLS spectrum analyzer as an IP, and as a bitstream for the RFSoC 4x2.
#   make ip          C simulation, C synthesis, packaging: build/spectrum_hls holds the IP and its reports
#   make cosim       C/RTL co-simulation of two frames, after make ip
#   make test        make ip, then the block design, implementation, rf.bit and rf.hwh in build/
#   make board IP=...    copy the bitstream to a board that runs PYNQ
#   make clean
# Needs v++, vitis-run and vivado on the PATH, a license that covers the XCZU48DR, and the board
# files (S2). Written from AMD's documentation and not yet run.

PYTHON  ?= python3
VIVADO  ?= vivado
IP      ?= 192.168.3.1
KERNEL  := ../spectrum-hls
OPTIONS := --config $(KERNEL)/hls_config.cfg --work_dir build/spectrum_hls

.PHONY: ip cosim test board clean

ip:
	mkdir -p build
	$(MAKE) -C $(KERNEL) vectors PYTHON=$(PYTHON)
	vitis-run --mode hls --csim $(OPTIONS)
	v++ -c --mode hls $(OPTIONS)
	vitis-run --mode hls --package $(OPTIONS)

cosim:
	vitis-run --mode hls --cosim $(OPTIONS)

test: ip
	cd build && $(VIVADO) -mode batch -nojournal -source ../build.tcl

board:
	scp build/rf.bit build/rf.hwh xilinx@$(IP):/home/xilinx/

clean:
	rm -rf build .Xil
