# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# Shared targets for the 230 labs.
#   make test       run the tests on your files (rtl/, or work/ in a Python lab)
#   make solution   run the same tests on the reference answers in solution/
#   make check      CI: the solution passes, and the untouched starter fails
#   make lint       Verilator on the SystemVerilog
#   make clean

PYTHON  ?= python3
STARTER ?= rtl
export PYTHONPATH := $(abspath .):$(abspath ..):$(PYTHONPATH)

.PHONY: test solution check lint clean

test:
	C230_SRC=$(STARTER) $(PYTHON) -m pytest -q tests

solution:
	C230_SRC=solution $(PYTHON) -m pytest -q tests

# A starter that passes its own tests teaches nothing, so CI fails the lab if it does.
check: solution
	@mkdir -p build
	@if C230_SRC=$(STARTER) $(PYTHON) -m pytest -q tests > build/starter.log 2>&1; then \
	  echo "check: the starter in $(STARTER)/ passes its tests, so the exercise proves nothing"; exit 1; \
	else echo "check: the starter in $(STARTER)/ fails, as it should"; fi

lint:
	@for d in rtl solution; do \
	  files=""; \
	  for f in $$(ls rtl/*.sv); do \
	    alt=$$d/$$(basename $$f); [ -f $$alt ] && files="$$files $$alt" || files="$$files $$f"; \
	  done; \
	  (cd tests && verilator --lint-only -Wall -Wno-DECLFILENAME -Wno-MULTITOP -Wno-UNUSEDSIGNAL -Wno-UNUSEDPARAM \
	    $$(for f in $$files; do echo ../$$f; done)) || exit 1; \
	done

clean:
	rm -rf build __pycache__ tests/__pycache__ work/__pycache__ solution/__pycache__ .pytest_cache tests/.pytest_cache
