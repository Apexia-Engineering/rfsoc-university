# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# 130 module 9: a user-space driver for the spectrum core, through UIO.
#   make test       your app/spec_uio.c against a core made of a file and a socket
#   make solution   the same tests on the reference answer
#   make specread   the program for the board, from solution/ (SRC=app for yours)
#   make check      CI: the solution passes and the starter fails
#   make clean
# kernel/ holds the same driver as a kernel module. qemu/ says how the logs in the lesson were made.

CC     ?= cc
PYTHON ?= python3
SRC    ?= solution
CFLAGS ?= -O2 -Wall -Wextra -std=gnu11
PYTEST := $(PYTHON) -m pytest -q -p no:cacheprovider

.PHONY: test solution specread check clean

test:
	SRC=app $(PYTEST) tests

solution:
	SRC=solution $(PYTEST) tests

specread:
	@mkdir -p build
	$(CC) $(CFLAGS) $(LDFLAGS) -Iapp -I../../../../capstone/sw -o build/specread app/specread.c $(SRC)/spec_uio.c -lm

check: specread solution
	@if SRC=app $(PYTEST) -x tests > build/starter.log 2>&1; then \
	  echo "check: the starter passes, so the exercise proves nothing"; exit 1; \
	else echo "check: the starter fails, as it should"; fi

clean:
	rm -rf build tests/__pycache__ fake/__pycache__ .pytest_cache
