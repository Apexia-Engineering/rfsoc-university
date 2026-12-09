# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# S1 module 4: your first cocotb test.
#   make test      run the cocotb test on GHDL and on Icarus Verilog
#   make clean

PYTHON ?= python3

.PHONY: test clean

test:
	$(PYTHON) -m pytest -q tests

clean:
	rm -rf build sim_build results.xml tests/__pycache__ .pytest_cache tests/.pytest_cache
