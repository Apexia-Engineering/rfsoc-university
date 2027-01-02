# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# Crossing constraints for async_fifo, scoped to the FIFO:
#   read_xdc -ref async_fifo async_fifo.xdc
# Written for a 100 MHz (10.000 ns) and a 307.2 MHz (3.255 ns) clock. Change both
# numbers if your clocks differ. Never add set_clock_groups between these two
# clocks: it outranks set_max_delay and would switch these two limits off.
#
# The names below are the register names in this lab's source. Check them in the
# synthesized netlist before you rely on them: a constraint that matches nothing
# is only a warning.

# 1. Each pointer bit must arrive within one clock period of the side it comes from.
set_max_delay -datapath_only -from [get_cells {wgray_reg[*]}] -to [get_cells {sync_w2r/first/*_reg[*]}] 10.000
set_max_delay -datapath_only -from [get_cells {rgray_reg[*]}] -to [get_cells {sync_r2w/first/*_reg[*]}] 3.255

# 2. No two bits of a pointer may arrive more than one clock period apart. Take the
#    shorter of the two periods for both, which is what AMD's examples do.
set_bus_skew -from [get_cells {wgray_reg[*]}] -to [get_cells {sync_w2r/first/*_reg[*]}] 3.255
set_bus_skew -from [get_cells {rgray_reg[*]}] -to [get_cells {sync_r2w/first/*_reg[*]}] 3.255

# 3. The memory is written on wclk and read on rclk. rempty guarantees a word has been
#    still for at least two rclk periods before anyone looks at it, so its path to the
#    reader is not timed between the clocks. Only needed if rdata is registered outside.
# set_false_path -from [get_cells {mem_reg*}] -to [get_cells {<your rdata register>}]
