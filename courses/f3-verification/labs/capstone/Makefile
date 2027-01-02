# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# F3 capstone: verify a FIFO and a streaming FIR filter. You write both tests.
#   make test            your tests on the good designs
#   make grade           then sixteen planted bugs, known only by letter
#   make fifo, make fir  one block at a time
#   make bug NAME=fifo_d what was changed for one letter. It spoils that one
#   make solution        grade the reference tests
#   make check           CI
#   make clean
# Add HDL=vhdl to run the VHDL versions on GHDL.

PYTHON ?= python3
HDL    ?= sv
GRADE  := $(PYTHON) ../grade.py --hdl $(HDL)

.PHONY: test grade fifo fir bug solution check clean

test:
	@$(GRADE) --good --bugs bugs_fifo.yaml
	@$(GRADE) --good --bugs bugs_fir.yaml

grade:
	@$(GRADE) --bugs bugs_fifo.yaml; a=$$?; $(GRADE) --bugs bugs_fir.yaml && [ $$a = 0 ]

fifo:
	@$(GRADE) --bugs bugs_fifo.yaml

fir:
	@$(GRADE) --bugs bugs_fir.yaml

bug:
	$(if $(NAME),,$(error Say which letter: make bug NAME=fifo_d))
	@$(GRADE) --bug $(NAME) --bugs bugs_$(firstword $(subst _, ,$(NAME))).yaml

solution:
	@$(GRADE) --tests solution --bugs bugs_fifo.yaml
	@$(GRADE) --tests solution --bugs bugs_fir.yaml

# Both reference tests pass the grade, and pass the VHDL designs. Both starters miss bugs.
check: solution
	@$(PYTHON) ../grade.py --hdl vhdl --good --tests solution --bugs bugs_fifo.yaml
	@$(PYTHON) ../grade.py --hdl vhdl --good --tests solution --bugs bugs_fir.yaml
	@mkdir -p build
	@for b in fifo fir; do \
	  if $(GRADE) --first --bugs bugs_$$b.yaml > build/starter.log 2>&1; then \
	    echo "check: the $$b starter passes the grade, so the exercise proves nothing"; exit 1; \
	  elif ! grep -q "good design  *passes" build/starter.log; then \
	    cat build/starter.log; echo "check: the $$b starter does not pass the good design"; exit 1; \
	  else echo "check: the $$b starter passes the good design and misses a bug, as it should"; fi; \
	done

clean:
	@rm -rf build __pycache__ */__pycache__ ../__pycache__
