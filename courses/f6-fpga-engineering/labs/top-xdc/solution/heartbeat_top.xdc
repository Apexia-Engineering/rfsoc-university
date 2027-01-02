# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# heartbeat_top on the RFSoC 4x2. RFSoC University, F6 module 2. Reference answer.

# ---- clocks first: everything below may refer to them
# The board clock is 200 MHz: 1000 / 200 = 5.000 ns. Only the positive half gets a clock.
create_clock -name sysclk -period 5.000 [get_ports clk200_p]

# ---- exceptions
# The button has no clock of its own; the synchronizer in the design handles it.
set_false_path -from [get_ports pb]
# The LEDs are slow and nothing samples them.
set_false_path -to [get_ports {led[*]}]

# ---- pins
set_property -dict {PACKAGE_PIN G13  IOSTANDARD DIFF_SSTL12} [get_ports clk200_p]
set_property -dict {PACKAGE_PIN G12  IOSTANDARD DIFF_SSTL12} [get_ports clk200_n]
set_property -dict {PACKAGE_PIN AV12 IOSTANDARD LVCMOS18} [get_ports pb]
set_property -dict {PACKAGE_PIN AR11 IOSTANDARD LVCMOS18} [get_ports {led[0]}]
set_property -dict {PACKAGE_PIN AW10 IOSTANDARD LVCMOS18} [get_ports {led[1]}]
set_property -dict {PACKAGE_PIN AT11 IOSTANDARD LVCMOS18} [get_ports {led[2]}]
set_property -dict {PACKAGE_PIN AU10 IOSTANDARD LVCMOS18} [get_ports {led[3]}]
