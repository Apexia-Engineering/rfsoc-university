# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# 120 module 2: one AXI GPIO between the processor and the LED controller. Run it with `make test`.
set here [file dirname [file normalize [info script]]]
source $here/../tcl/c120.tcl

c120::project gpio_blinky
c120::rtl $here/../gpio-blinky/rtl {gpio_blinky_top}
c120::rtl $here/../gpio-blinky/[c120::setting SRC solution] {led_ctrl}
c120::xdc $here/gpio_blinky.xdc

create_bd_design system

# One AXI port out of the processor. The preset switches on a second one, which nothing here uses.
c120::ps ps PSU__USE__M_AXI_GP0 1 PSU__USE__M_AXI_GP1 0
c120::cell proc_sys_reset reset
c120::cell smartconnect axi CONFIG.NUM_SI 1 CONFIG.NUM_MI 1

# Channel 1 only drives (ctrl), channel 2 only listens (status).
c120::cell axi_gpio gpio CONFIG.C_IS_DUAL 1 \
  CONFIG.C_GPIO_WIDTH 32  CONFIG.C_ALL_OUTPUTS 1 \
  CONFIG.C_GPIO2_WIDTH 32 CONFIG.C_ALL_INPUTS_2 1

c120::port O clk 1 clk
c120::port O resetn 1 rst
c120::port O ctrl 32
c120::port I status 32

c120::wire ps/pl_clk0 ps/maxihpm0_fpd_aclk reset/slowest_sync_clk axi/aclk gpio/s_axi_aclk clk
c120::wire ps/pl_resetn0 reset/ext_reset_in
c120::wire reset/peripheral_aresetn axi/aresetn gpio/s_axi_aresetn resetn
c120::bus  ps/M_AXI_HPM0_FPD axi/S00_AXI
c120::bus  axi/M00_AXI gpio/S_AXI
c120::wire gpio/gpio_io_o ctrl
c120::wire gpio/gpio2_io_i status
c120::address gpio/S_AXI/Reg 0xA0000000 64K

c120::close_bd
if {[c120::setting STOP ""] eq "project"} { return }
c120::build gpio_blinky_top core
