# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# The evidence behind this course's gut checks: a finished design, one mistake, and what the tools say.
#   make test               every case gives exactly what the lesson shows
#   make show CASE=latch    run one case and print it; the edited copy stays in build/latch/
#   make counts             LUTs and flip-flops of the lab designs (needs Yosys: pip install yowasp-yosys)
#   make update             write expected/ again after changing a case
#   make clean

PYTHON ?= python3
CASE   ?= latch

.PHONY: test show counts update clean

test:
	$(PYTHON) evidence.py

show:
	$(PYTHON) evidence.py $(CASE)

counts:
	$(PYTHON) evidence.py --counts

update:
	$(PYTHON) evidence.py --update

clean:
	rm -rf build
