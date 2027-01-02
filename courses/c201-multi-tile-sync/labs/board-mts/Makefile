# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# 201 modules 6 and 7: synchronize a ZCU208, ZCU216 or RFSoC 4x2, measure it, keep the record.
#   make test    the script on a simulated board (CI runs it; no hardware)
#   make demo    before and after, then 150 simulated power cycles of a marginal board

PYTHON ?= python3

.PHONY: test demo clean

test:
	$(PYTHON) -m pytest -q tests

demo:
	$(PYTHON) mts_board.py --simulate --board ZCU216
	$(PYTHON) mts_board.py --simulate --board ZCU216 --runs 150 --restart power --arrival 1660

clean:
	rm -rf __pycache__ tests/__pycache__ .pytest_cache tests/.pytest_cache ../driver-sim/build ../driver-sim/__pycache__ ../mts-model/__pycache__ ../skew/__pycache__
