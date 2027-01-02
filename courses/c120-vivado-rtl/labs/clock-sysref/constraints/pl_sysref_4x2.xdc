# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# The PL copies of the RF reference and of SYSREF on the RFSoC 4x2, from the LMK04828.
# RFSoC University, 120 module 10. Pins: Real Digital RFSoC 4x2 Reference Manual Rev A6.
# The converters' own pins (adc*_clk, dac*_clk, sysref_in, vin*, vout*) need no constraint.

set_property PACKAGE_PIN AN11 [get_ports pl_clk_p]
set_property PACKAGE_PIN AP11 [get_ports pl_clk_n]
set_property PACKAGE_PIN AP18 [get_ports pl_sysref_p]
set_property PACKAGE_PIN AR18 [get_ports pl_sysref_n]
set_property IOSTANDARD LVDS [get_ports {pl_clk_p pl_clk_n pl_sysref_p pl_sysref_n}]

# Both pairs reach the chip through capacitors, with 100 ohms across each pair on the board and
# nothing that sets the DC level (Real Digital's schematic). So the input buffer has to supply that
# level, and the equalizer must then be on (UG571). Same as for the board's 100 MHz clock in S2.
set_property DQS_BIAS     TRUE      [get_ports {pl_clk_p pl_sysref_p}]
set_property EQUALIZATION EQ_LEVEL0 [get_ports {pl_clk_p pl_sysref_p}]

# 122.88 MHz with the register file of the base overlay. Another file, another period.
create_clock -period 8.138 -name pl_clk [get_ports pl_clk_p]

# When does SYSREF change, seen from the clock edge at the chip's pins? These two numbers belong
# to your board and your LMK04828 settings. Here: between 1.0 and 1.5 ns after the edge.
set_input_delay -clock pl_clk -min 1.000 [get_ports pl_sysref_p]
set_input_delay -clock pl_clk -max 1.500 [get_ports pl_sysref_p]
