# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# F4 module 6: everything around the AMD FFT core that you can check without Vivado:
# the configuration word, the scaling schedule, the output order and the testbench.
# labs/xfft-vivado then runs the same testbench on the real core.
#   make demo    pack a configuration word and print what each field is

PYTHON ?= python3
export PYTHONPATH := $(abspath ..):$(PYTHONPATH)

.PHONY: test demo clean
test:
	$(PYTHON) -m pytest -q tests
demo:
	$(PYTHON) xfft.py --points 1024
clean:
	rm -rf build tests/__pycache__ __pycache__ .pytest_cache tests/.pytest_cache
