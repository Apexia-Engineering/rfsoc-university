# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
# WRONG ON PURPOSE. peak* was meant. p* also catches phase, which must move every clock.
create_clock -name clk -period 3.255 [get_ports clk]
create_clock -name ctl_clk -period 10.000 [get_ports ctl_clk]
set_multicycle_path 4 -setup -to [get_cells p*]
set_multicycle_path 3 -hold -to [get_cells p*]
set_max_delay -datapath_only 6.500 -from [get_cells limit_held_reg*] -to [get_cells limit_reg*]
set_max_delay -datapath_only 3.255 -from [get_cells go_ctl*] -to [get_cells go_sync*]
