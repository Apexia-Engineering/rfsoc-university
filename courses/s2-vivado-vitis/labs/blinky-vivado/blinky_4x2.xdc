# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# Pins and timing for blinky_4x2 on the RFSoC 4x2. Pin numbers, frequencies and I/O standards
# are from Real Digital's RFSoC 4x2 Reference Manual (Rev A6), Appendix A.

# ---------------------------------------------------------------- the 100 MHz clock
# SYS_CLK_100M: made by the Si5395 from its own stored settings, so it runs from power-on.
set_property PACKAGE_PIN AM15 [get_ports sys_clk_p]
set_property PACKAGE_PIN AN15 [get_ports sys_clk_n]
set_property IOSTANDARD  LVDS [get_ports {sys_clk_p sys_clk_n}]

# On the board this clock passes through two 10 nF capacitors (C920, C921), with 100 ohms across
# the pair at the chip (R267) and nothing to set its DC level. The input buffer must supply that
# level itself. UG571: for an AC-coupled LVDS input in an HP bank, DQS_BIAS = TRUE gives VCCO/2,
# and EQUALIZATION must then be EQ_LEVEL0 or higher. These pins are in bank 64, an HP bank whose
# VCCO is 1.8 V, so the level is 0.9 V. Never use DQS_BIAS on a clock that is DC-coupled.
# The properties go on the P port, which drives the buffer.
set_property DQS_BIAS     TRUE      [get_ports sys_clk_p]
set_property EQUALIZATION EQ_LEVEL0 [get_ports sys_clk_p]

# The line every timing check starts from: 100 MHz is a period of 10 ns.
create_clock -name sys_clk -period 10.000 [get_ports sys_clk_p]

# ---------------------------------------------------------------- the button and the LEDs
set_property PACKAGE_PIN AN12 [get_ports urst_n]
set_property IOSTANDARD  LVCMOS18 [get_ports urst_n]

set_property PACKAGE_PIN AR11 [get_ports {led[0]}]
set_property PACKAGE_PIN AW10 [get_ports {led[1]}]
set_property PACKAGE_PIN AT11 [get_ports {led[2]}]
set_property PACKAGE_PIN AU10 [get_ports {led[3]}]
set_property IOSTANDARD  LVCMOS18 [get_ports {led[*]}]

# A finger and an eye have no clock. Say so, instead of leaving the paths unconstrained.
set_false_path -from [get_ports urst_n]
set_false_path -to   [get_ports {led[*]}]
