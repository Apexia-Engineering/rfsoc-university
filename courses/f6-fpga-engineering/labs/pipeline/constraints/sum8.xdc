# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# sum8 at 491.52 MHz: 1000 / 491.52 = 2.0345 ns, rounded down. RFSoC University, F6 module 4.
create_clock -name clk -period 2.034 [get_ports clk]
