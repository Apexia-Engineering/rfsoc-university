# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# F1 module 1: write the register of peak_hold.
#   make hello   run your design by hand and print every change (tb/tb_hello.sv)
#   make order   prove that line order does not matter (tb/tb_order.sv)
TOP := peak_hold
include ../lab.mk

.PHONY: hello order
hello:
	@mkdir -p build
	iverilog -g2012 -o build/hello.vvp rtl/peak_hold.sv tb/tb_hello.sv
	vvp -n build/hello.vvp

order:
	@mkdir -p build
	iverilog -g2012 -o build/order.vvp tb/tb_order.sv
	vvp -n build/order.vvp
