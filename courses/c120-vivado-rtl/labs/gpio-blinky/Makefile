# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# 120 module 2. You edit rtl/led_ctrl.vhd or rtl/led_ctrl.sv.
#   make rates       how fast each bit of a 100 MHz counter blinks, and what the eye makes of it
#   make registers   what synthesis keeps of led_ctrl, connected and not connected
#   make test, make solution, make check, make clean: see ../c120lab.mk
include ../c120lab.mk

.PHONY: rates registers
rates:
	$(PYTHON) rates.py
registers:
	C120_SRC=solution C120_HDL=$(HDL) $(PYTHON) registers.py
