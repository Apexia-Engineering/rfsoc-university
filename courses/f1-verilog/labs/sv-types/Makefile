# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# F1 module 11: statistics of a burst, with a package, enums and packed structs.
#   make iface     run your design behind an interface port (Verilator)
#   make unique    a `unique case` whose promise is broken, as code and as gates
#   make compare   the cost with structs and without (Yosys)
#   make support   which SystemVerilog features your three tools accept (a few minutes)
TOP  := burst_stats
PKGS := capture_pkg.sv
include ../lab.mk

.PHONY: iface unique compare support
iface:
	@$(PYTHON) -m pytest -q -k interface tests

unique:
	@$(PYTHON) unique/run.py

compare:
	@$(PYTHON) compare.py

support:
	@$(PYTHON) support/support.py
