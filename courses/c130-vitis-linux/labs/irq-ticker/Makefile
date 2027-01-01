# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# 130 module 5: a timer interrupt and what it costs. See ../standalone/lab.mk for the targets.
#   make show       run the board's program against the model, with a good handler and with a bad one
#   make load       how the load grows with the rate, and how large a block should be
#   make flag       the same eight lines of C, compiled three ways
include ../standalone/lab.mk
CC := gcc

.PHONY: show load flag
show:
	$(PYTHON) show.py
load:
	$(PYTHON) irq_model.py
flag:
	@mkdir -p build
	@for f in "-O0" "-O2" "-O2 -DWITH_VOLATILE"; do $(CC) $$f flag.c -o build/flag; \
	  printf "gcc %-20s " "$$f"; timeout 5 build/flag || echo "still waiting after 5 s"; done
