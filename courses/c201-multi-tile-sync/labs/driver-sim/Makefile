# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# 201 module 3: AMD's multi-tile sync driver, compiled for your laptop, on simulated registers.
#   make test     the driver against our reading of it and against AMD's own example log
#   make demo     a healthy run, then every fault
#   make clean
#
# amd/xrfdc_mts.c is an unmodified copy from https://github.com/Xilinx/embeddedsw, commit 5aebf0defb,
# XilinxProcessorIPLib/drivers/rfdc/src (MIT license, AMD's copyright). Needs a C compiler (CC).

PYTHON ?= python3

.PHONY: test demo clean

test:
	$(PYTHON) -m pytest -q tests

demo:
	$(PYTHON) mts_driver.py
	$(PYTHON) mts_driver.py --faults

clean:
	rm -rf build __pycache__ tests/__pycache__ .pytest_cache tests/.pytest_cache ../mts-model/__pycache__
