# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# 130 module 10: stream a capture over the network, and account for every packet.
#   make test       your app/account.py, then the sender and the receiver over loopback
#   make solution   the same tests on the reference answer
#   make demo       one clean run over UDP, one over TCP and one over a bad network
#   make sender     the C program for the board, in build/sender
#   make check      CI: the solution passes and the starter fails
#   make clean

CC     ?= cc
PYTHON ?= python3
CFLAGS ?= -O2 -Wall -Wextra -std=gnu11
PYTEST := $(PYTHON) -m pytest -q -p no:cacheprovider

.PHONY: test solution demo sender check clean

test:
	SRC=app $(PYTEST) tests

solution:
	SRC=solution $(PYTEST) tests

sender:
	@mkdir -p build
	$(CC) $(CFLAGS) -o build/sender src/sender.c

demo: sender
	@for how in udp tcp; do echo "--- $$how"; \
	  $(PYTHON) src/capture.py $$how 5005 --bind 127.0.0.1 --samples 3600000 --check-ramp & sleep 1; \
	  build/sender -n 10000 -r 20 $$how 127.0.0.1 5005; wait; done
	@echo "--- udp, through a bad network"; \
	  $(PYTHON) src/relay.py 5004 127.0.0.1 5005 --burst 0.001 90 --swap 0.01 --twice 0.005 & r=$$!; \
	  $(PYTHON) src/capture.py udp 5005 --bind 127.0.0.1 --samples 3600000 --check-ramp & c=$$!; sleep 1; \
	  build/sender -n 10000 -r 20 udp 127.0.0.1 5004; wait $$c; kill $$r

check: solution
	@mkdir -p build
	@if SRC=app $(PYTEST) -x tests > build/starter.log 2>&1; then \
	  echo "check: the starter passes, so the exercise proves nothing"; exit 1; \
	else echo "check: the starter fails, as it should"; fi

clean:
	rm -rf build src/__pycache__ app/__pycache__ solution/__pycache__ tests/__pycache__ .pytest_cache
