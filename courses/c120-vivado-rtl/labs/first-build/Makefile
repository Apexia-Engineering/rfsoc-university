# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# 120 module 1. You edit gate.py.
#   make judge       run your gate on every build in builds/
#   make test, make solution, make check, make clean: see ../c120lab.mk
include ../c120lab.mk

.PHONY: judge
judge:
	@for b in builds/*.json; do echo "== $$b"; $(PYTHON) gate.py $$b --expect expect.json || true; done
