# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# F4 module 7: the three-multiplier complex multiply, and a tool that names I/Q faults.
#   make dsp    count the multipliers Yosys maps to DSP48E2 slices
include ../lab.mk

YOSYS ?= yowasp-yosys

.PHONY: dsp
dsp:
	@for t in cmul4 cmul3; do \
	  f=solution/$$t.sv; [ -f $$f ] || f=rtl/$$t.sv; \
	  $(YOSYS) -q -p "read_verilog -sv $$f; synth_xilinx -family xcup -top $$t; tee -o build/$$t.stat stat" >/dev/null 2>&1 || exit 1; \
	  awk -v t=$$t '/DSP48E2/ {n += ($$1 == "DSP48E2") ? $$2 : $$1} END {print t ": " n+0 " DSP48E2"}' build/$$t.stat; \
	done

dsp: | build
build:
	@mkdir -p build
