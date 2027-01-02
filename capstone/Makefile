# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# The Tier 1 capstone core: golden model, RTL and tests.
#   make test      lint, then the model and the RTL against each other (CI runs it)
#   make lint      Verilator with every warning on, both ways of filling the ROMs
#   make accept    the six acceptance tests on a capture made by the golden model
#   make synth     Yosys resource estimate at N = 4096 (several minutes)
#   make mutate    break the RTL in 30 or so ways and check that the tests notice (slow)
#   make tables    window and twiddle tables as .mem files, in build/tables

PYTHON ?= python3
RTL    := $(sort $(wildcard rtl/*.sv)) rtl/spectrum_core.v

.PHONY: test lint accept synth mutate tables clean

test: lint
	$(PYTHON) -m pytest -q tests

lint:
	verilator --lint-only -Wall --top-module spectrum_core $(RTL)
	verilator --lint-only -Wall -DSPECTRUM_TABLE_FILES --top-module spectrum_core $(RTL)

accept:
	$(PYTHON) model/acceptance.py --simulate build/demo

synth:
	$(PYTHON) synth.py

mutate:
	$(PYTHON) tests/mutate.py

tables:
	$(PYTHON) model/make_tables.py build/tables

clean:
	rm -rf build __pycache__ model/__pycache__ tests/__pycache__ .pytest_cache tests/.pytest_cache
