# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# 110 module 7: the RF data converter's bookkeeping, on a model and on a board.
#   make test      the model's rules and the health report (no board; CI runs it)
#   make demo      a mixer setting that is stored but not applied
#   make board     the health report of the base overlay (PYNQ image, as root)

PYTHON ?= python3

.PHONY: test demo board clean

test:
	$(PYTHON) -m pytest -q tests

demo:
	$(PYTHON) rfdc_model.py

board:
	$(PYTHON) health.py --board

clean:
	rm -rf __pycache__ tests/__pycache__ .pytest_cache tests/.pytest_cache
