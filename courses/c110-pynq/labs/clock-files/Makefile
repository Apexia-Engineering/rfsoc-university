# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# 110 module 8: clock chip register files, and what a wrong reference does.
#   make test      the reader, the checks, the retuning and the arithmetic (no board; CI runs it)
#   make board     decode every LMK04828 and LMX2594 file PYNQ has installed (PYNQ image). Files made for
#                  another board's input clock get PROBLEM lines: that is the point of looking
#   make error     a 500 MHz reference where the software expects 491.52

PYTHON ?= python3

.PHONY: test board error clean

test:
	$(PYTHON) -m pytest -q tests

board:
	-@d=$$($(PYTHON) -c "import importlib.util as u, os; print(os.path.dirname(u.find_spec('xrfclk').origin))") && \
	  $(PYTHON) tics.py $$d/LMK04828_*.txt $$d/LMX2594_*.txt

error:
	$(PYTHON) clock_error.py

clean:
	rm -rf __pycache__ tests/__pycache__ .pytest_cache tests/.pytest_cache LMX2594_*.txt
