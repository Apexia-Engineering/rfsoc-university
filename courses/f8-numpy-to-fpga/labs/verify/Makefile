# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# F8 module 5: a cocotb testbench graded by the bugs it catches.
#   make test      run your work/bench.py on the good filter and on seven broken ones
#   make good      run it on the good filter only, with the log
#   make caught    print one line per broken filter
#   make align     late or wrong? three failures compared at several shifts
PYTEST_ARGS := -q -p no:cacheprovider --tb=line --show-capture=no
CHECK_HDL := sv
STARTER_HDL := sv
include ../lab.mk

.PHONY: good caught align

align:
	@$(PYTHON) align.py

good:
	F8_SRC=work $(PYTHON) -m pytest -q -p no:cacheprovider -s tests -k good

caught:
	@F8_SRC=work $(PYTHON) -m pytest -p no:cacheprovider tests -v 2>&1 | grep -E "::test_.*(PASSED|FAILED)" | sed -E 's/.*::test_([a-z_]+)(\[[^]]*\])? *(PASSED|FAILED).*/\1\2 \3/' | awk '{r = $$2; print (r == "PASSED" ? "ok      " : "MISSED  ") $$1}'

# CI runs every broken filter in SystemVerilog, and the ones that matter most in VHDL.
check: vhdl-too
.PHONY: vhdl-too
vhdl-too:
	HDL=vhdl F8_SRC=solution $(PYTHON) -m pytest $(PYTEST_ARGS) tests -k "good or gap or harmless"
