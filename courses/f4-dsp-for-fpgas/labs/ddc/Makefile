# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# F4 capstone: a bit-true digital down-converter.
#   make nco | mixer | cic | fir | ddc     test one block of your design (add HDL=vhdl or HDL=verilog)
#   make report                            the model's measured level, noise, spurs and ripple
#   make dsp                               count the DSP48E2 slices Yosys maps the reference design to
#   make mem                               rebuild the sine table and the filter coefficients
include ../lab.mk

YOSYS ?= yowasp-yosys

.PHONY: nco mixer cic fir ddc report dsp mem
nco mixer cic fir ddc:
	F4_SRC=rtl $(PYTHON) -m pytest -q tests/test_hdl.py -k "test_$@["

report:
	$(PYTHON) report.py

dsp:
	@mkdir -p build
	cd tests && $(YOSYS) -q -p "read_verilog -sv ../solution/nco.sv ../solution/mixer.sv ../solution/cic_decim.sv ../solution/fir_decim2.sv ../rtl/ddc.sv; synth_xilinx -family xcup -top ddc; tee -o ../build/ddc.stat stat" > /dev/null
	@grep -E "DSP48E2|RAMB|FDRE|LUT|SRL|RAM32" build/ddc.stat

mem:
	$(PYTHON) make_mem.py
