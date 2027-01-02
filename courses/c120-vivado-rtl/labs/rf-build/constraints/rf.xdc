# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# What the tools cannot know about the design of 120 modules 11 to 15. The RF pins have fixed places,
# and the RF Data Converter, SmartConnect, FIFO and reset IP bring constraints of their own.

# The clock meters' Gray counters: each bit may take any time up to just under one period of the
# clock that is measured (3.255 ns), so that two steps of the count cannot overtake each other.
# -datapath_only leaves the clock skew out and, unlike a false path, still limits the wires.
set_max_delay -datapath_only 3.000 \
  -from [get_cells -hierarchical -filter {NAME =~ *build_info*/u_*/gray_reg[*]}] \
  -to   [get_cells -hierarchical -filter {NAME =~ *build_info*/u_*/gray_s1_reg[*]}]

set_property BITSTREAM.CONFIG.USR_ACCESS TIMESTAMP [current_design]
set_property BITSTREAM.GENERAL.COMPRESS TRUE [current_design]
