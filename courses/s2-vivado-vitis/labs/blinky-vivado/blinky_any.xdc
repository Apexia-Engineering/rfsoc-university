# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# Timing only, for building the blinky core on a part your license covers. No pins, so Vivado
# places the ports where it likes and there is no bitstream.
create_clock -name clk -period 10.000 [get_ports clk]
set_property IOSTANDARD LVCMOS18 [get_ports {clk rst_n led[*]}]
set_false_path -from [get_ports rst_n]
set_false_path -to   [get_ports {led[*]}]
