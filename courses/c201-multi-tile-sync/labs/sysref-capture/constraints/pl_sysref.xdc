# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# PL SYSREF capture at 500 MHz. Written from AMD UG903 and PG269, not run by this course's CI.
# Port names follow rtl/sysref_capture with differential input buffers in front of it.

create_clock -period 2.000 -name pl_clk [get_ports pl_clk_p]

# When SYSREF reaches its pins, measured from the rising edge of PL_CLK at its own pins.
# Here the clock chip is set to launch SYSREF about a third of a period after PL_CLK. Replace both
# numbers with yours: the clock chip's programmed delay, plus the trace length difference, with the
# chip's output skew added to one and taken from the other.
set_input_delay -clock [get_clocks pl_clk] -min 0.600 [get_ports sysref_p]
set_input_delay -clock [get_clocks pl_clk] -max 0.720 [get_ports sysref_p]
