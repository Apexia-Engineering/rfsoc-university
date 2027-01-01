# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# 130 module 13: which layer between the PL and your program is broken?
#   make test       your app/doctor.py on twelve made-up boards
#   make solution   the same tests on the reference answer
#   make check      CI: the solution passes and the starter fails
#   make clean
# On a board, as root:  python3 pl_doctor.py 0xA0000000 0x10000 "pl_ps_irq0[0]" uio_pdrv_genirq

PYTHON ?= python3
PYTEST := $(PYTHON) -m pytest -q -p no:cacheprovider

.PHONY: test solution check clean

test:
	SRC=app $(PYTEST) tests

solution:
	SRC=solution $(PYTEST) tests

check: solution
	@mkdir -p build
	@if SRC=app $(PYTEST) -x tests > build/starter.log 2>&1; then \
	  echo "check: the starter passes, so the exercise proves nothing"; exit 1; \
	else echo "check: the starter fails, as it should"; fi

clean:
	rm -rf build __pycache__ app/__pycache__ solution/__pycache__ tests/__pycache__ .pytest_cache
