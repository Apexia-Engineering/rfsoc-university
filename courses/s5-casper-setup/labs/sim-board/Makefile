# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# S5 modules 6 and 9: practise casperfpga on a simulated board, then run the smoke test.
#   make fpg        write the practice design files into build/
#   make board      start a healthy simulated board (add FAULT=no-clock, or MYSTERY=3)
#   make smoke      run the smoke test on it, from a second terminal (HOST= and FPG= for a real board)
#   make test       check your classify() in starter/health.py
#   make solution   the same tests on the answer in solution/
#   make check      CI: everything passes with the solution, and the starter fails

PYTHON ?= python3
HOST   ?= 127.0.0.1
FPG    ?= build/sim_platform.fpg
FAULT  ?= none

.PHONY: fpg board smoke test solution check clean

fpg: build/sim_platform.fpg build/sim_zcu208_numbers.fpg

build/sim_platform.fpg: make_fpg.py
	$(PYTHON) make_fpg.py $@

build/sim_zcu208_numbers.fpg: make_fpg.py
	$(PYTHON) make_fpg.py $@ --clk 250 --pl 125

board:
	$(PYTHON) simboard.py $(if $(MYSTERY),--mystery $(MYSTERY),--fault $(FAULT))

smoke: fpg
	$(PYTHON) smoke.py $(HOST) --fpg $(FPG)

test:
	S5_SRC=starter $(PYTHON) -m pytest -q tests/test_health.py

solution:
	S5_SRC=solution $(PYTHON) -m pytest -q tests

check: solution
	@mkdir -p build
	@if S5_SRC=starter $(PYTHON) -m pytest -q -x tests/test_health.py > build/starter.log 2>&1; then \
	  echo "check: the starter passes its own tests, so the exercise proves nothing"; exit 1; \
	else echo "check: the starter fails, as it should"; fi

clean:
	rm -rf build __pycache__ */__pycache__ .pytest_cache tests/.pytest_cache
