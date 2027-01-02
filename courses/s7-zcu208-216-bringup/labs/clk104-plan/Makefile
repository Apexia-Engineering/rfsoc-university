# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# S7 module 5: read a CLK104 clock file and switch its 10 MHz reference.
#   make test       the checks (no board; CI runs it)
#   make board      program the CLK104 and report every lock (ZCU208 or ZCU216 with PYNQ, as root)

PYTHON ?= python3

.PHONY: test board clean

test:
	$(PYTHON) -m pytest -q tests

board:
	$(PYTHON) clk104_plan.py --board

clean:
	rm -rf __pycache__ tests/__pycache__ .pytest_cache tests/.pytest_cache
