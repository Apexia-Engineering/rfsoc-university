# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# F7 module 7: finish a synchronous FIFO, read an asynchronous one, and size both.
TOP := fifo_sync
include ../lab.mk

# Print the level of fifo_async as each side sees it, beside the true level.
.PHONY: views
views:
	@mkdir -p build
	iverilog -g2012 -o build/two_views tb/two_views.sv rtl/fifo_async.sv && build/two_views
