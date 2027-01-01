# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# 160 module 6: window, FFT and power from MATLAB; control, averaging and registers from capstone/.
#   make test       the capstone's own tests on your exercise/chain_adapter.sv
#   make solution   the same on the reference adapter
#   make check      CI: the solution passes and the untouched exercise fails
#   make words      what each FFT word length does to the noise floor
#   make compare FILE=vectors/p_matlab.txt
#                   judge a spectrum that MATLAB or your board produced against the golden model
# The tests use a stand-in for the generated chain. To run them on the real one:
#   make solution CHAIN=matlab/codegen/spectrum_chain/hdlsrc N=4096

PYTHON ?= python3
CHAIN  ?=
N      ?= 64
export LAB_CHAIN := $(CHAIN)
export LAB_N     := $(N)

.PHONY: test solution check words vectors compare clean

test:
	LAB_SRC=exercise $(PYTHON) -m pytest -q tests

solution:
	LAB_SRC=solution $(PYTHON) -m pytest -q tests

check: solution
	@if LAB_SRC=exercise $(PYTHON) -m pytest -q -x tests > /dev/null 2>&1; then \
	  echo "check: the untouched exercise passes its tests, so it proves nothing"; exit 1; \
	else echo "check: the exercise fails until it is filled in, as it should"; fi

words:
	$(PYTHON) word_length.py

vectors:
	$(PYTHON) compare.py --write vectors

compare:
	$(PYTHON) compare.py $(FILE)

clean:
	rm -rf build __pycache__ tests/__pycache__ .pytest_cache tests/.pytest_cache tests/*.xml
