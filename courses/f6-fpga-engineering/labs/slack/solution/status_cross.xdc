# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# status_cross has two clocks that have nothing to do with each other.
# RFSoC University, F6 module 8. Reference answer.
create_clock -name clk_rf  -period 3.255  [get_ports clk_rf]
create_clock -name clk_reg -period 10.000 [get_ports clk_reg]

# The clocks are unrelated, and the only signal between them passes a two-register
# synchronizer. So there is no edge relation to check. Module 13 covers the choices.
set_clock_groups -asynchronous -group [get_clocks clk_rf] -group [get_clocks clk_reg]
