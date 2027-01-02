# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# 120 module 5: a second clock from the processor, and a meter for it. Run it with `make test`.
set here [file dirname [file normalize [info script]]]
source $here/../tcl/c120.tcl

c120::project clk_meter
c120::rtl $here/../clk-meter/rtl {clk_meter_top}
c120::rtl $here/../clk-meter/[c120::setting SRC solution] {clk_meter}
c120::xdc $here/clk_meter.xdc

create_bd_design system

set mhz [c120::setting PL1_MHZ 300]
set ps [c120::ps ps PSU__USE__M_AXI_GP0 1 PSU__USE__M_AXI_GP1 0 \
  PSU__FPGA_PL1_ENABLE 1 PSU__CRL_APB__PL1_REF_CTRL__FREQMHZ $mhz]

# What you asked for is a wish. What you got is in the ACT_FREQMHZ parameters.
foreach {n want} [list 0 100 1 $mhz] {
  c120::say "pl_clk$n: asked for $want MHz, got [get_property CONFIG.PSU__CRL_APB__PL${n}_REF_CTRL__ACT_FREQMHZ $ps] MHz"
}

c120::cell proc_sys_reset reset
c120::cell smartconnect axi CONFIG.NUM_SI 1 CONFIG.NUM_MI 1
c120::cell axi_gpio gpio CONFIG.C_IS_DUAL 1 \
  CONFIG.C_GPIO_WIDTH 32  CONFIG.C_ALL_OUTPUTS 1 \
  CONFIG.C_GPIO2_WIDTH 32 CONFIG.C_ALL_INPUTS_2 1

c120::port O clk 1 clk
c120::port O meas_clk 1 clk
c120::port I status 32

c120::wire ps/pl_clk0 ps/maxihpm0_fpd_aclk reset/slowest_sync_clk axi/aclk gpio/s_axi_aclk clk
c120::wire ps/pl_clk1 meas_clk
c120::wire ps/pl_resetn0 reset/ext_reset_in
c120::wire reset/peripheral_aresetn axi/aresetn gpio/s_axi_aresetn
c120::bus  ps/M_AXI_HPM0_FPD axi/S00_AXI
c120::bus  axi/M00_AXI gpio/S_AXI
c120::wire gpio/gpio2_io_i status
c120::address gpio/S_AXI/Reg 0xA0000000 64K

c120::close_bd
if {[c120::setting STOP ""] eq "project"} { return }
c120::build clk_meter_top core
