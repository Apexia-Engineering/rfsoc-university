# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# heartbeat_top on the RFSoC 4x2. RFSoC University, F6 module 2.
# STARTER: this file has six mistakes. `make lint` lists their symptoms.

# The button has no clock of its own; the synchronizer in the design handles it.
set_false_path -from [get_ports pb]

# The LEDs are slow and nothing samples them.
set_output_delay -clock sysclk 0.0 [get_ports {led[*]}]

# The board clock is 200 MHz.
create_clock -name sysclk -period 200 [get_ports clk200_p]
create_clock -name sysclk_n -period 5.000 [get_ports clk200_n]

# Pins
set_property PACKAGE_PIN G13 [get_ports clk200_p]
set_property PACKAGE_PIN G12 [get_ports clk200_n]
set_property IOSTANDARD DIFF_SSTL12 [get_ports {clk200_p clk200_n}]
set_property PACKAGE_PIN AV12 [get_ports PB]
set_property IOSTANDARD LVCMOS18 [get_ports pb]
set_property PACKAGE_PIN AR11 [get_ports {led[0]}]
set_property PACKAGE_PIN AW10 [get_ports {led[1]}]
set_property PACKAGE_PIN AW10 [get_ports {led[2]}]
set_property PACKAGE_PIN AU10 [get_ports {led[3]}]
set_property IOSTANDARD LVCMOS18 [get_ports {led[0] led[1] led[2]}]
