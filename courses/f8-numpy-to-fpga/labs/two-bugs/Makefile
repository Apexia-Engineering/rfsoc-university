# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# F8 module 4: two bugs, eight samples. Exercise suggested on r/FPGA by SiliconForgeReserve.
#   make eight           print the two tables of eight numbers, and nothing else
#   make eight IDLE=127  the same, with 127 on the data bus during the gap
#   make test            the same two runs, then 500 random samples with gaps and stalls
#   make model           the expected numbers from Python alone
include ../lab.mk

.PHONY: eight model

eight:
	@F8_SRC=work $(PYTHON) -m pytest -q -p no:cacheprovider -s tests 2>&1 | grep -E "^(Run |   n |[ 0-9]{4} +(-?[0-9]+ +)?(-?[0-9]+|None) +(-?[0-9]+|None)( +<--)?$$)" || true

model:
	@$(PYTHON) -c "x=[127,127,127,-128,-128,-128,0,0]; p=[0,0]+x; print([(p[n+2]+2*p[n+1]+p[n])//4 for n in range(8)])"
