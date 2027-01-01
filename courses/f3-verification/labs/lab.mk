# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# Shared targets for the F3 labs. In this course you write the test, and planted bugs grade it.
#
#   make test                 your test on the good design. It must pass
#   make grade                your test on the good design and on every planted bug
#   make bug NAME=drops_last  one planted bug: what was changed, and what your test said
#   make solution             grade the reference test in solution/
#   make check                CI: the reference passes the grade in both languages, the starter does not
#   make clean
#
# Add HDL=vhdl to run the VHDL version of the design on GHDL. The default, HDL=sv, uses Icarus.

PYTHON ?= python3
HDL    ?= sv
NAME   ?=
GRADE  := $(PYTHON) ../grade.py

.PHONY: test grade bug solution check clean

test:
	@$(GRADE) --good --hdl $(HDL)

grade:
	@$(GRADE) --hdl $(HDL)

bug:
	$(if $(NAME),,$(error Say which bug: make bug NAME=... The names are in the output of make grade))
	@$(GRADE) --bug $(NAME) --hdl $(HDL)

solution:
	@$(GRADE) --tests solution --hdl $(HDL)

# A starter that already catches everything teaches nothing, so CI fails the lab if it does.
check:
	@$(GRADE) --tests solution --hdl sv
	@$(GRADE) --tests solution --hdl vhdl --good
	@mkdir -p build
	@if $(GRADE) --hdl sv --first > build/starter.log 2>&1; then \
	  echo "check: the starter test passes the grade, so the exercise proves nothing"; exit 1; \
	elif ! grep -q "good design  *passes" build/starter.log; then \
	  cat build/starter.log; echo "check: the starter test does not even pass the good design"; exit 1; \
	else echo "check: the starter passes the good design and misses planted bugs, as it should"; fi

clean:
	@rm -rf build sim_build results.xml __pycache__ */__pycache__ ../__pycache__
