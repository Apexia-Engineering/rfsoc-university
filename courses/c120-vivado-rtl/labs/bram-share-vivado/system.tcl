# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# The block design of modules 3 and 4: processor, one AXI GPIO, one AXI BRAM controller.
# The memory itself is not in here. It is in our own HDL, where a simulator can test it.
create_bd_design system

c120::ps ps PSU__USE__M_AXI_GP0 1 PSU__USE__M_AXI_GP1 0
c120::cell proc_sys_reset reset
c120::cell smartconnect axi CONFIG.NUM_SI 1 CONFIG.NUM_MI 2
c120::cell axi_gpio gpio CONFIG.C_IS_DUAL 1 \
  CONFIG.C_GPIO_WIDTH 32  CONFIG.C_ALL_OUTPUTS 1 \
  CONFIG.C_GPIO2_WIDTH 32 CONFIG.C_ALL_INPUTS_2 1

# One port is enough: the processor does not read and write in the same clock. Read latency stays at
# 1, so the memory must answer one clock after the address.
c120::cell axi_bram_ctrl bram CONFIG.DATA_WIDTH 32 CONFIG.SINGLE_PORT_BRAM 1

c120::port O clk 1 clk
c120::port O resetn 1 rst
c120::port O ctrl 32
c120::port I status 32
c120::port O bram_en
c120::port O bram_we 4
c120::port O bram_addr 13
c120::port O bram_wdata 32
c120::port I bram_rdata 32

c120::wire ps/pl_clk0 ps/maxihpm0_fpd_aclk reset/slowest_sync_clk axi/aclk gpio/s_axi_aclk bram/s_axi_aclk clk
c120::wire ps/pl_resetn0 reset/ext_reset_in
c120::wire reset/peripheral_aresetn axi/aresetn gpio/s_axi_aresetn bram/s_axi_aresetn resetn
c120::bus  ps/M_AXI_HPM0_FPD axi/S00_AXI
c120::bus  axi/M00_AXI gpio/S_AXI
c120::bus  axi/M01_AXI bram/S_AXI
c120::wire gpio/gpio_io_o ctrl
c120::wire gpio/gpio2_io_i status
c120::wire bram/bram_en_a bram_en
c120::wire bram/bram_we_a bram_we
c120::wire bram/bram_addr_a bram_addr
c120::wire bram/bram_wrdata_a bram_wdata
c120::wire bram/bram_rddata_a bram_rdata

c120::address gpio/S_AXI/Reg  0xA0000000 64K
c120::address bram/S_AXI/Mem0 0xA0010000 8K
c120::close_bd
