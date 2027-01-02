# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# Shared targets for the 250 labs you complete yourself. Your file is in work/.
#   make test       run the tests on your answer in work/
#   make solution   run the same tests on the reference answer in solution/
#   make check      CI: the solution passes, and the untouched starter in work/ fails
#   make clean

PYTHON ?= python3

.PHONY: test solution check clean

test:
	C250_SRC=work $(PYTHON) -m pytest -q tests

solution:
	C250_SRC=solution $(PYTHON) -m pytest -q tests

# A starter that passes its own tests teaches nothing, so CI fails the lab if it does.
check: solution
	@if C250_SRC=work $(PYTHON) -m pytest -q -x tests > /dev/null 2>&1; then \
	  echo "check: the starter in work/ passes its tests, so the exercise proves nothing"; exit 1; \
	else echo "check: the starter in work/ fails, as it should"; fi

clean:
	rm -rf __pycache__ */__pycache__ .pytest_cache tests/.pytest_cache ../__pycache__
