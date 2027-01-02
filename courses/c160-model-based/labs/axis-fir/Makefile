# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# 160 module 2: give a generated filter an AXI4-Stream interface that never loses a sample.
#   make test HDL=sv      the tests on exercise/axis_fir.sv     (Icarus)
#   make test HDL=vhdl    the tests on exercise/axis_fir.vhd    (GHDL)
#   make solution         the tests on both reference answers
#   make check            CI: both solutions pass and both untouched exercises fail
#   WAVES=1 make test     writes a waveform into build/

PYTHON ?= python3
HDL    ?= sv

.PHONY: test solution check clean

test:
	LAB_SRC=exercise LAB_HDL=$(HDL) $(PYTHON) -m pytest -q tests

solution:
	LAB_SRC=solution LAB_HDL=sv,vhdl $(PYTHON) -m pytest -q tests

check: solution
	@for h in sv vhdl; do \
	  if LAB_SRC=exercise LAB_HDL=$$h $(PYTHON) -m pytest -q -x tests > /dev/null 2>&1; then \
	    echo "check: the untouched $$h exercise passes, so it proves nothing"; exit 1; \
	  else echo "check: the $$h exercise fails until it is filled in, as it should"; fi; done

clean:
	rm -rf build __pycache__ tests/__pycache__ .pytest_cache tests/.pytest_cache tests/*.xml
