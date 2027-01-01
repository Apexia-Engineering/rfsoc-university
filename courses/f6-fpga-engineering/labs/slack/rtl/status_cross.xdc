# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# status_cross has two clocks that have nothing to do with each other.
# RFSoC University, F6 module 8. STARTER: nobody told the timing tool that.
create_clock -name clk_rf  -period 3.255  [get_ports clk_rf]
create_clock -name clk_reg -period 10.000 [get_ports clk_reg]
