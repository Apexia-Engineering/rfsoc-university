# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# 150 module 6: a clock calculator for the RFDC yellow block on the RFSoC 4x2.
#   make test       the checks (add MLIB_DEVEL_PATH=... to compare with CASPER's own code too)
#   make show       the settings of CASPER's spectrometer

PYTHON ?= python3

.PHONY: test show clean

test:
	$(PYTHON) -m pytest -q tests

show:
	$(PYTHON) rfdc_clock.py --fs 3932.16 --dec 2 --spc 8 --user 245.76 --iq --center 983.04

clean:
	rm -rf __pycache__ tests/__pycache__ .pytest_cache tests/.pytest_cache
