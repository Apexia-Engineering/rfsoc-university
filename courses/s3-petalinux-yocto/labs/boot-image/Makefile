# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# S3 boot image lab (module 5). Python only, no AMD tools.
#   make demo                      build three small example images and look inside them
#   make inspect F=path/BOOT.BIN   look inside your own BOOT.BIN, image.ub, .bit or .xsa
#   make test                      CI runs it
#   make clean

PYTHON ?= python3

.PHONY: demo inspect test clean

demo:
	@mkdir -p build
	$(PYTHON) make_example.py build
	$(PYTHON) inspect_image.py build/BOOT.BIN build/BOOT-nobit.BIN build/image.ub

inspect:
	$(PYTHON) inspect_image.py $(F)

test:
	$(PYTHON) -m pytest -q tests

clean:
	rm -rf build __pycache__ tests/__pycache__ .pytest_cache tests/.pytest_cache ../__pycache__
