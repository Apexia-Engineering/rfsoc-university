# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# S6 smoke test: one fixed-point FIR, three ways, one set of answers.
#   make test       everything that runs without MATLAB (CI runs it)
#   make vectors    write vectors/x.txt and vectors/y_expected.txt from the Python model
#   make rtl        simulate rtl/fir_core.v in Icarus and compare it with the model
#   make rtl DUT=path/to/codegen/fir_core/hdlsrc/fir_core.v
#                   the same test on the Verilog that HDL Coder wrote for you
#   make matlab     compare vectors/y_matlab.txt, written by matlab/run_smoke.m, with the model

PYTHON ?= python3
DUT    ?= rtl/fir_core.v

.PHONY: test vectors rtl matlab clean

test:
	$(PYTHON) -m pytest -q tests

vectors:
	$(PYTHON) fir_model.py --write vectors

rtl:
	@mkdir -p build
	iverilog -g2012 -Wall -Wno-timescale -o build/tb_fir.vvp $(DUT) tb/tb_fir.v
	vvp -n build/tb_fir.vvp +x=vectors/x.txt +y=build/y_rtl.txt
	$(PYTHON) compare.py vectors/y_expected.txt build/y_rtl.txt

matlab:
	$(PYTHON) compare.py vectors/y_expected.txt vectors/y_matlab.txt

clean:
	rm -rf build __pycache__ tests/__pycache__ .pytest_cache tests/.pytest_cache
