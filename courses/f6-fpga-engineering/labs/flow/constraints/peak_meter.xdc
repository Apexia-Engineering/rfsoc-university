# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# peak_meter constraints. RFSoC University, F6 module 1.
# 307.2 MHz, the fabric clock of the base design in course 101: 1000 / 307.2 = 3.255 ns.
create_clock -name clk -period 3.255 [get_ports clk]
