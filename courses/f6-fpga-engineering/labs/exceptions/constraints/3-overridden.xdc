# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
# WRONG ON PURPOSE. Clock groups outrank everything, so the two limits below do nothing.
create_clock -name clk -period 3.255 [get_ports clk]
create_clock -name ctl_clk -period 10.000 [get_ports ctl_clk]
set_multicycle_path 4 -setup -from [get_cells level*] -to [get_cells peak*]
set_multicycle_path 3 -hold -from [get_cells level*] -to [get_cells peak*]
set_clock_groups -asynchronous -group [get_clocks clk] -group [get_clocks ctl_clk]
set_max_delay -datapath_only 6.500 -from [get_cells limit_held_reg*] -to [get_cells limit_reg*]
set_max_delay -datapath_only 3.255 -from [get_cells go_ctl*] -to [get_cells go_sync*]
