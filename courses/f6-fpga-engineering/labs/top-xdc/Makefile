# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# F6 module 2: fix the constraints file of a real top level.
#   make lint            check constraints/heartbeat_top.xdc against the top level
#   make test            the same check, as a pass or fail
HDLS := vhdl
include ../lab.mk

.PHONY: lint
lint:
	$(PYTHON) xdc_lint.py rtl/heartbeat_top.vhd constraints/heartbeat_top.xdc --expect clk200_p=200
