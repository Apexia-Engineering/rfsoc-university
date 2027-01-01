# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# 130 module 2: the first bare-metal program. See ../standalone/lab.mk for the targets.
#   make show       run hello.c on this computer, with your fixed.c
#   make printf     what AMD's xil_printf makes of some formats
#   make uart       what the terminal shows when the UART's clock is not what the software was told
include ../standalone/lab.mk

.PHONY: show printf uart
show:
	$(PYTHON) show.py
printf:
	$(PYTHON) show.py printf
uart:
	@for real in 100 150 66.667 50; do echo; echo "told 100 MHz, really $$real MHz"; $(PYTHON) uart_clock.py --told 100 --real $$real; done
