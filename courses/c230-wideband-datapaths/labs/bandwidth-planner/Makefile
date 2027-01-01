# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# 230 modules 4 and 5: does it fit? A tool to use, not an exercise, so there is no starter.
PYTHON ?= python3

.PHONY: test clean
test:
	$(PYTHON) -m pytest -q tests
	$(PYTHON) planner.py --board rfsoc4x2 --streams 1 > /dev/null

clean:
	rm -rf __pycache__ tests/__pycache__ .pytest_cache
