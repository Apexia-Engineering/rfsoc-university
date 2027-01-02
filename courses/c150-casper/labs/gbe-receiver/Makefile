# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# 150 module 8: receive CASPER's 100GbE sample packets and account for the lost ones.
#   make test       check your Ledger in starter/ledger.py
#   make solution   the same tests, and the network tests, with the answer in solution/
#   make check      CI: everything passes with the solution, and the starter fails
#   make demo       a sender and a receiver on this computer (add DEMO="--switch-drops 0.01")

PYTHON ?= python3
DEMO   ?=

.PHONY: test solution check demo clean

test:
	C150_SRC=starter $(PYTHON) -m pytest -q tests/test_ledger.py

solution:
	C150_SRC=solution $(PYTHON) -m pytest -q tests

check: solution
	@mkdir -p build
	@if C150_SRC=starter $(PYTHON) -m pytest -q -x tests/test_ledger.py > build/starter.log 2>&1; then \
	  echo "check: the starter passes its own tests, so the exercise proves nothing"; exit 1; \
	else echo "check: the starter fails, as it should"; fi

demo:
	$(PYTHON) netlab.py demo $(DEMO)

clean:
	rm -rf build __pycache__ */__pycache__ .pytest_cache tests/.pytest_cache
