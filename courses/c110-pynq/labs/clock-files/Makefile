# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# 110 module 8: clock chip register files, and what a wrong reference does.
#   make test      the reader, the checks, the retuning and the arithmetic (no board; CI runs it)
#   make board     decode every register file PYNQ has installed (PYNQ image)
#   make error     a 500 MHz reference where the software expects 491.52

PYTHON ?= python3

.PHONY: test board error clean

test:
	$(PYTHON) -m pytest -q tests

board:
	$(PYTHON) tics.py $$($(PYTHON) -c "import importlib.util as u, glob, os; print(*glob.glob(os.path.join(os.path.dirname(u.find_spec('xrfclk').origin), 'LM*4828*.txt')), *glob.glob(os.path.join(os.path.dirname(u.find_spec('xrfclk').origin), 'LMX2594_491*.txt')))")

error:
	$(PYTHON) clock_error.py

clean:
	rm -rf __pycache__ tests/__pycache__ .pytest_cache tests/.pytest_cache LMX2594_*.txt
