# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# S3 host check (modules 1 and 2). No root needed; it changes nothing.
#   make run                          check this machine for PetaLinux, in this folder's disk
#   make run FLOW=yocto-wrynose DIR=/build
#   make test                         the rules, on made-up hosts (CI runs it)

PYTHON ?= python3
FLOW   ?= petalinux
DIR    ?= .

.PHONY: run test clean

run:
	$(PYTHON) check_host.py --flow $(FLOW) --dir $(DIR)

test:
	$(PYTHON) -m pytest -q tests

clean:
	rm -rf __pycache__ tests/__pycache__ .pytest_cache tests/.pytest_cache
