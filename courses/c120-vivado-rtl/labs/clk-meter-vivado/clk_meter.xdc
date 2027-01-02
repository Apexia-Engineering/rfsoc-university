# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# The board's 100 MHz clock, as in the S2 blinky: Real Digital's reference manual, appendix A.
set_property -dict {PACKAGE_PIN AM15 IOSTANDARD LVDS} [get_ports sys_clk_p]
set_property -dict {PACKAGE_PIN AN15 IOSTANDARD LVDS} [get_ports sys_clk_n]
# It reaches the chip through capacitors, so the input buffer has to supply the DC level (UG571).
set_property DQS_BIAS     TRUE      [get_ports sys_clk_p]
set_property EQUALIZATION EQ_LEVEL0 [get_ports sys_clk_p]
create_clock -name sys_clk -period 10.000 [get_ports sys_clk_p]

# Three clocks that know nothing of each other. clk_meter hands over one toggling bit at a time
# through synchronizers, and the counts it hands over have long stopped changing.
set_clock_groups -asynchronous -group sys_clk -group clk_pl_0 -group clk_pl_1
