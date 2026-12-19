# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# uart_echo constraints. RFSoC University, F2 module 17.

# The one clock: 100 MHz. Every timing check Vivado makes starts from this line.
create_clock -name clk -period 10.000 [get_ports clk]

# rx comes from outside with no clock of its own; the two-flip-flop
# synchronizer in uart_rx handles it, so timing analysis can ignore the input.
set_false_path -from [get_ports rx]

# rst comes from a button, also with no clock of its own. A real design passes
# it through a reset synchronizer first (F6); this one does not yet, so the
# path is excluded here rather than reported as failing.
set_false_path -from [get_ports rst]

# tx and led are slow outputs: nothing downstream samples them with this clock.
set_false_path -to [get_ports {tx led}]

# Pin assignments go here once a board is chosen, for example:
#   set_property -dict {PACKAGE_PIN <pin> IOSTANDARD LVCMOS18} [get_ports clk]
#   set_property -dict {PACKAGE_PIN <pin> IOSTANDARD LVCMOS18} [get_ports rx]
#   set_property -dict {PACKAGE_PIN <pin> IOSTANDARD LVCMOS18} [get_ports tx]
