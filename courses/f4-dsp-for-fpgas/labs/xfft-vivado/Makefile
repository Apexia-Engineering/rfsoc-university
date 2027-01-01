# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# F4 module 6: generate the AMD FFT core, run labs/xfft's testbench on it in the
# Vivado simulator, and judge the result with the same Python as the stand-in.
#   make test                              the safe schedule, 2 2 2 3
#   make test SCHEDULE="0 1 1 1"           too little scaling: watch OVFLO
#   make test PART=xczu7ev-ffvc1156-2-e    a part the free tier covers
#
# Run it from a shell where Vivado is on the PATH (source settings64.sh, S2).

VIVADO   ?= vivado
PYTHON   ?= python3
PART     ?= xczu48dr-ffvg1517-1-e
SCHEDULE ?= 2 2 2 3

.PHONY: test clean

test:
	$(PYTHON) ../xfft/vectors.py make build --schedule $(SCHEDULE)
	cd build && PART=$(PART) $(VIVADO) -mode batch -nojournal -nolog -source ../build.tcl
	$(PYTHON) ../xfft/vectors.py check build --schedule $(SCHEDULE)

clean:
	rm -rf build .Xil
