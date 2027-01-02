# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# S3 smoke test (module 7).
#   make board HOST=petalinux@<board address>   run the checks on the board over SSH
#   make test                                   the checks on made-up boards (CI runs it)

PYTHON ?= python3

.PHONY: board test clean

board:
	@test -n "$(HOST)" || { echo "make board HOST=user@address"; exit 1; }
	ssh "$(HOST)" sh -s < smoke.sh

test:
	sh -n smoke.sh
	$(PYTHON) -m pytest -q tests

clean:
	rm -rf tests/__pycache__ .pytest_cache tests/.pytest_cache
