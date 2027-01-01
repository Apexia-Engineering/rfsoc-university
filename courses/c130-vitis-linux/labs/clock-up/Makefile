# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# 130 module 7: start the clock chips from a program. Needs cc, Python and pytest.
#   make test       your app/clockup.c against the simulated board
#   make solution   the same tests on the reference answer
#   make demo       the reference answer on six simulated boards, five of them broken
#   make clockup    the program itself, from solution/ (SRC=app for yours). Runs on the board too
#   make check      CI: the solution passes and the starter fails
#   make clean

CC     ?= cc
PYTHON ?= python3
SRC    ?= solution
CFLAGS ?= -O2 -Wall -Wextra -std=gnu11
PYTEST := $(PYTHON) -m pytest -q -p no:cacheprovider

.PHONY: test solution demo clockup check clean

test:
	SRC=app $(PYTEST) tests

solution:
	SRC=solution $(PYTEST) tests

clockup:
	@mkdir -p build
	$(CC) $(CFLAGS) -Iapp -o build/clockup board/main.c board/linux_spi.c board/names.c sim/board.c $(SRC)/clockup.c

demo: clockup
	$(PYTHON) tests/plan_files.py build
	@for f in none no-spi nobody lmk-dead dac-lmx-dead no-10mhz; do echo "--- $$f"; \
	  build/clockup --sim $$f build/lmk.txt build/lmx.txt; done; true

check: clockup solution
	@mkdir -p build
	@if SRC=app $(PYTEST) -x tests > build/starter.log 2>&1; then \
	  echo "check: the starter passes, so the exercise proves nothing"; exit 1; \
	else echo "check: the starter fails, as it should"; fi

clean:
	rm -rf build tests/__pycache__ .pytest_cache
