# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# 120 module 4. You edit read_ila.py.
#   make plan        what an ILA costs and how much time it shows, for a few sizes
#   make show        print the two captures in captures/
#   make captures    make them again, from a simulation of the module 3 design
#   make test, make solution, make check, make clean: see ../c120lab.mk
include ../c120lab.mk

.PHONY: plan show captures
plan:
	$(PYTHON) plan.py
show:
	@for c in captures/*.csv; do echo "== $$c"; $(PYTHON) show.py $$c; done
captures:
	C120_SRC=solution C120_HDL=$(HDL) $(PYTHON) tests/make_captures.py
