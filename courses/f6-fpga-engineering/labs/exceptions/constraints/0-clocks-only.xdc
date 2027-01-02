# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
# Where every design starts: the clocks and nothing else.
create_clock -name clk -period 3.255 [get_ports clk]
create_clock -name ctl_clk -period 10.000 [get_ports ctl_clk]
