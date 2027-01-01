# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# 130 module 12, the capstone: a headless spectrum analyzer on the network.
#   make run        the server on http://localhost:8080, simulated (SRC=app for your publisher)
#   make test       your app/publisher.py, then the whole server and the six acceptance tests
#   make solution   the same tests on the reference answer
#   make accept     only the acceptance tests, against a server on this computer
#   make libspec    the C driver of module 9 as a library, for the board: build/libspec.so
#   make install DESTDIR=/opt/spectrumd      on the board, as root: programs, library, service
#   make check      CI: the solution passes and the starter fails
#   make clean

CC     ?= cc
PYTHON ?= python3
SRC    ?= solution
CFLAGS ?= -O2 -Wall -Wextra -std=gnu11
PYTEST := $(PYTHON) -m pytest -q -p no:cacheprovider

.PHONY: run test solution accept libspec install check clean

run:
	SRC=$(SRC) $(PYTHON) server/spectrumd.py

test:
	SRC=app $(PYTEST) tests

solution:
	SRC=solution $(PYTEST) tests

accept:
	@mkdir -p build
	@SRC=$(SRC) $(PYTHON) server/spectrumd.py --port 8091 & p=$$!; sleep 2; \
	  $(PYTHON) server/client.py http://127.0.0.1:8091 --accept build/captures; r=$$?; kill $$p; exit $$r

libspec:
	@mkdir -p build
	$(CC) $(CFLAGS) -shared -fPIC -I../uio/app -I../../../../capstone/sw -o build/libspec.so ../uio/solution/spec_uio.c

# The board needs Python without NumPy, and none of the course around it.
install: libspec
	install -d $(DESTDIR)/server $(DESTDIR)/solution $(DESTDIR)/web
	install -m 644 server/protocol.py server/instrument.py server/spectrumd.py $(DESTDIR)/server/
	install -m 644 $(SRC)/publisher.py $(DESTDIR)/solution/
	install -m 644 web/index.html web/spectrum.js $(DESTDIR)/web/
	install -m 755 build/libspec.so $(DESTDIR)/

check: solution
	@if SRC=app $(PYTEST) -x tests > build/starter.log 2>&1; then \
	  echo "check: the starter passes, so the exercise proves nothing"; exit 1; \
	else echo "check: the starter fails, as it should"; fi

clean:
	rm -rf build server/__pycache__ app/__pycache__ solution/__pycache__ tests/__pycache__ .pytest_cache
