# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# F8 module 9, the capstone: an FM broadcast receiver from NumPy to RTL.
#   make golden             run the receiver in integers and in floating point, and measure the audio
#   make test BLOCK=fir     one block at a time: mixer, fir, disc, deemph, then chain
#   make test               every block, then the chain
#   make full               40 ms of radio through your RTL, and the audio measured
#   make listen             build/listen.wav: a short tune through the golden receiver
#   make tables             rewrite the ROM contents in tables/
#   make resources          count the cells of the whole receiver with Yosys, if you have it
BLOCK ?=
export BLOCK
STARTER_HDL := sv
include ../lab.mk

.PHONY: golden full listen tables resources

YOSYS := $(shell command -v yosys || command -v yowasp-yosys)

golden:
	$(PYTHON) golden.py

full:
	@$(PYTHON) run_full.py | grep -E "^(RTL|[0-9]+ Hz)|Error|differ"

listen:
	$(PYTHON) golden.py --listen

tables:
	$(PYTHON) golden.py --tables

resources:
	@mkdir -p build
	@if [ -z "$(YOSYS)" ]; then echo "Yosys is not installed: pip install yowasp-yosys"; else \
	  $(YOSYS) -q -p "read_verilog -sv rtl/fm_rx.sv rtl/fm_mixer.sv $(wildcard work/*.sv); synth_xilinx -family xcup -flatten -top fm_rx -noiopad -noclkbuf; tee -o build/fm_rx.txt stat" 2> build/yosys.log; \
	  grep -E "DSP48|FD[RSCP]E|LUT|RAM|SRL" build/fm_rx.txt; fi
