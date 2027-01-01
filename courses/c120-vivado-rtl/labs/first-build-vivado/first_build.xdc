# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# Pins from Real Digital's 4x2_LED_PB__SW.xdc (RFSoC4x2-BSP) and the reference manual, appendix A.
# There is no create_clock here. The clock comes from the processor, and its IP brings the constraint.
set_property -dict {PACKAGE_PIN AR11 IOSTANDARD LVCMOS18} [get_ports {led[0]}]
set_property -dict {PACKAGE_PIN AW10 IOSTANDARD LVCMOS18} [get_ports {led[1]}]
set_property -dict {PACKAGE_PIN AT11 IOSTANDARD LVCMOS18} [get_ports {led[2]}]
set_property -dict {PACKAGE_PIN AU10 IOSTANDARD LVCMOS18} [get_ports {led[3]}]

# Nobody samples an LED with a clock.
set_false_path -to [get_ports {led[*]}]
