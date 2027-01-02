# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# Pins from Real Digital's 4x2_LED_PB__SW.xdc (RFSoC4x2-BSP) and the reference manual, appendix A.
set_property -dict {PACKAGE_PIN AR11 IOSTANDARD LVCMOS18} [get_ports {led[0]}]
set_property -dict {PACKAGE_PIN AW10 IOSTANDARD LVCMOS18} [get_ports {led[1]}]
set_property -dict {PACKAGE_PIN AT11 IOSTANDARD LVCMOS18} [get_ports {led[2]}]
set_property -dict {PACKAGE_PIN AU10 IOSTANDARD LVCMOS18} [get_ports {led[3]}]

set_property -dict {PACKAGE_PIN AN13 IOSTANDARD LVCMOS18} [get_ports {sw[0]}]
set_property -dict {PACKAGE_PIN AU12 IOSTANDARD LVCMOS18} [get_ports {sw[1]}]
set_property -dict {PACKAGE_PIN AW11 IOSTANDARD LVCMOS18} [get_ports {sw[2]}]
set_property -dict {PACKAGE_PIN AV11 IOSTANDARD LVCMOS18} [get_ports {sw[3]}]

# A fifth button, URST on AN12, is active low. The four here are active high.
set_property -dict {PACKAGE_PIN AV12 IOSTANDARD LVCMOS18} [get_ports {pb[0]}]
set_property -dict {PACKAGE_PIN AV10 IOSTANDARD LVCMOS18} [get_ports {pb[1]}]
set_property -dict {PACKAGE_PIN AW9 IOSTANDARD LVCMOS18} [get_ports {pb[2]}]
set_property -dict {PACKAGE_PIN AT12 IOSTANDARD LVCMOS18} [get_ports {pb[3]}]

# Fingers and eyes have no clock. The inputs go through two flip-flops in led_ctrl.
set_false_path -to   [get_ports {led[*]}]
set_false_path -from [get_ports {sw[*] pb[*]}]
