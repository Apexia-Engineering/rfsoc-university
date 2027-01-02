# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# F4 module 10: an NCO phase and an FIR that take 2, 4 or 8 samples per clock.
#   make dsp    multipliers against samples per clock, as Yosys maps them
include ../lab.mk

YOSYS ?= yowasp-yosys

.PHONY: dsp
dsp:
	@mkdir -p build
	@for l in 1 2 4 8; do \
	  (cd tests && $(YOSYS) -q -p "read_verilog -sv ../solution/ssr_fir.sv; chparam -set L $$l ssr_fir; synth_xilinx -family xcup -flatten -top ssr_fir; tee -o ../build/fir$$l.stat stat") > /dev/null 2>&1 || exit 1; \
	  awk -v l=$$l '$$2 == "DSP48E2" {n = $$1} END {print l " samples per clock: " n+0 " DSP48E2"}' build/fir$$l.stat; \
	done
