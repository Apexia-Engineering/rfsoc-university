# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# 150 module 5: shared BRAM and snapshot bytes to spectra and samples. Uses ../sim-spec.
#   make mistakes   the same bytes, decoded right and wrong
#   make compare    the spectrum from the memories against one made from a snapshot
#   make test       check your starter/decode.py
#   make solution   the same checks on the answer
#   make check      CI: everything passes with the solution, and the starter fails

PYTHON ?= python3

.PHONY: mistakes compare test solution check clean

mistakes:
	$(PYTHON) mistakes.py

compare:
	$(PYTHON) compare.py

test:
	C150_SRC=starter $(PYTHON) -m pytest -q tests

solution:
	C150_SRC=solution $(PYTHON) -m pytest -q tests

check: solution
	@mkdir -p build
	@if C150_SRC=starter $(PYTHON) -m pytest -q -x tests > build/starter.log 2>&1; then \
	  echo "check: the starter passes its own tests, so the exercise proves nothing"; exit 1; \
	else echo "check: the starter fails, as it should"; fi

clean:
	rm -rf build __pycache__ */__pycache__ .pytest_cache tests/.pytest_cache ../sim-spec/__pycache__
