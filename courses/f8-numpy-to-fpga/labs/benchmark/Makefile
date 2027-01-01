# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# F8 module 7: benchmark the filter honestly.
#   make test      check your work/speedup.py, and that every version is bit-true
#   make bench     time Python, NumPy, SciPy and C on this machine
#   make sweep     the same for blocks from 256 samples to 1 million
#   make trap      a benchmark that measures nothing, and the same one fixed
include ../lab.mk

CC := gcc

.PHONY: bench sweep trap

bench:
	$(PYTHON) bench.py

sweep:
	$(PYTHON) bench.py --sweep

trap:
	@mkdir -p build
	@$(CC) -O3 trap.c -o build/trap && echo "output thrown away:" && ./build/trap
	@$(CC) -O3 -DUSE_IT trap.c -o build/trap && echo "output used:" && ./build/trap
