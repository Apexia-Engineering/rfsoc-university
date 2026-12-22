# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# 101 module 7: the base overlay's tone, its level against gain, the NCO word, and coherence.
#   make test       the helpers' checks (no board; CI runs it)
#   make simulate   a simulated gain sweep and phase check
#   make board      the gain sweep on the board this runs on (PYNQ image, as root)

PYTHON ?= python3

.PHONY: test simulate board clean

test:
	$(PYTHON) -m pytest -q tests

simulate:
	$(PYTHON) first_transmit.py --simulate

board:
	$(PYTHON) first_transmit.py --board

clean:
	rm -rf __pycache__ tests/__pycache__ .pytest_cache tests/.pytest_cache ../first-capture/__pycache__
