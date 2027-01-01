# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# Shared targets for the F7 labs that are Python only. Your files are in work/.
#   make test       run the tests on your code in work/
#   make solution   the same tests on the reference answer in solution/
#   make check      CI: the solution passes, and the untouched starter in work/ fails
#   make clean

PYTHON ?= python3
export PYTHONPATH := $(abspath .):$(abspath ..):$(PYTHONPATH)

.PHONY: test solution check clean

test:
	F7_SRC=work $(PYTHON) -m pytest -q tests

solution:
	F7_SRC=solution $(PYTHON) -m pytest -q tests

check: solution
	@mkdir -p build
	@if F7_SRC=work $(PYTHON) -m pytest -q -x tests > build/starter.log 2>&1; then \
	  echo "check: the starter in work/ passes its tests, so the exercise proves nothing"; exit 1; \
	else echo "check: the starter in work/ fails, as it should"; fi

clean:
	rm -rf build __pycache__ work/__pycache__ solution/__pycache__ tests/__pycache__ .pytest_cache tests/.pytest_cache
