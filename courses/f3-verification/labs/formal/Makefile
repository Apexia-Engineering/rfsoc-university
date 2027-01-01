# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# F3 module 6: properties for iq_pack, checked by a solver instead of by stimulus.
#   make test       your properties on the good design: bounded check, proof, cover
#   make grade      then the seven planted bugs of module 3
#   make solution   the same with the reference properties
#   make depth      one bug, looked for in 5 clocks and then in 12
#   make vacuous    what one careless assumption hides
#   make corner     two claims about all 2^64 inputs of a complex multiplier
#   make silent     one failing assertion, six ways to run it, and who notices
#   make tools      what each open tool accepts of SystemVerilog's assertions
#   make check      CI
#   make clean
# Needs: pip install yowasp-yosys z3-solver

PYTHON ?= python3
PROVE  := $(PYTHON) prove.py

.PHONY: test grade solution depth vacuous corner silent tools check clean

test:
	@$(PROVE)

grade:
	@$(PROVE) --grade

solution:
	@$(PROVE) --props solution --grade

depth:
	@$(PROVE) --file deep/fifo_level.sv --top fifo_level --depth 5
	@! $(PROVE) --file deep/fifo_level.sv --top fifo_level --depth 12

vacuous:
	@! $(PROVE) --props solution --assume m_tready --grade

corner:
	@! $(PROVE) --file corner/im_sum.sv --top im_sum --depth 1
	@$(PROVE) --file corner/re_sum.sv --top re_sum --depth 1

silent:
	@silent/silent.sh

tools:
	@$(PYTHON) sva_support.py

# The reference catches every bug, the starter does not, and the demonstrations still say what the
# lesson says they do.
# Verilator builds C++, which is slow, so CI leaves it out of `silent`.
check: export VERILATOR := 0
check: solution depth corner silent
	@mkdir -p build
	@if $(PROVE) --grade --first > build/starter.log 2>&1; then \
	  echo "check: the starter properties pass the grade, so the exercise proves nothing"; exit 1; \
	elif ! grep -q "bmc *PASS" build/starter.log; then \
	  cat build/starter.log; echo "check: the starter properties fail on the good design"; exit 1; \
	else echo "check: the starter properties hold for the good design and miss a bug, as they should"; fi

clean:
	@rm -rf build vunit_out __pycache__ */__pycache__ ../__pycache__
