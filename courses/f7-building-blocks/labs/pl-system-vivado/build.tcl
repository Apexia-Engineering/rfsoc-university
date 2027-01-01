# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# F7 module 16: a block design with AXI GPIO, an AXI BRAM controller and an AXI DMA.
#
#   processor --HPM0--> ctrl SmartConnect --> gpio, bram_ctrl, dma registers
#   dma --MM2S and S2MM--> data SmartConnect --HP0--> DDR
#   dma stream out --> fifo --> dma stream in        (a loopback)
#   gpio channel 1 (out) --> gpio channel 2 (in)     (a loopback)
#
# MODE=check stops after validation. MODE=bitstream goes all the way.

set part       [expr {[info exists ::env(PART)] ? $::env(PART) : "xczu1cg-sbva484-1-e"}]
set board_part [expr {[info exists ::env(BOARD_PART)] ? $::env(BOARD_PART) : ""}]
set mode       [expr {[info exists ::env(MODE)] ? $::env(MODE) : "check"}]

create_project -force blocks ./blocks -part $part
if {$board_part ne ""} {
  set_property BOARD_PART $board_part [current_project]
}
create_bd_design blocks

# Without a version number in the name, Vivado takes the one it has.
proc block {vln name} {
  return [create_bd_cell -type ip -vlnv $vln $name]
}

# ------------------------------------------------------------ blocks
set ps [block xilinx.com:ip:zynq_ultra_ps_e zynq_ps]
if {$board_part ne ""} {
  # The board's preset sets up DDR, clocks and pins. Without it the design can be
  # checked and built, but it cannot run on a board.
  apply_bd_automation -rule xilinx.com:bd_rule:zynq_ultra_ps_e -config {apply_board_preset "1"} $ps
}
set_property -dict [list \
  CONFIG.PSU__USE__M_AXI_GP0 {1} \
  CONFIG.PSU__USE__M_AXI_GP1 {0} \
  CONFIG.PSU__USE__M_AXI_GP2 {0} \
  CONFIG.PSU__USE__S_AXI_GP2 {1} \
  CONFIG.PSU__SAXIGP2__DATA_WIDTH {128} \
  CONFIG.PSU__USE__IRQ0 {1} \
  CONFIG.PSU__FPGA_PL0_ENABLE {1} \
  CONFIG.PSU__CRL_APB__PL0_REF_CTRL__FREQMHZ {100} \
] $ps

set rst [block xilinx.com:ip:proc_sys_reset rst]

set ctrl [block xilinx.com:ip:smartconnect ctrl]
set_property -dict [list CONFIG.NUM_SI {1} CONFIG.NUM_MI {3}] $ctrl

set data [block xilinx.com:ip:smartconnect data]
set_property -dict [list CONFIG.NUM_SI {2} CONFIG.NUM_MI {1}] $data

set gpio [block xilinx.com:ip:axi_gpio gpio]
set_property -dict [list \
  CONFIG.C_GPIO_WIDTH {32} \
  CONFIG.C_ALL_OUTPUTS {1} \
  CONFIG.C_IS_DUAL {1} \
  CONFIG.C_GPIO2_WIDTH {32} \
  CONFIG.C_ALL_INPUTS_2 {1} \
] $gpio

set bram_ctrl [block xilinx.com:ip:axi_bram_ctrl bram_ctrl]
set_property CONFIG.SINGLE_PORT_BRAM {1} $bram_ctrl
set bram [block xilinx.com:ip:blk_mem_gen bram]
set_property CONFIG.use_bram_block {BRAM_Controller} $bram

set dma [block xilinx.com:ip:axi_dma dma]
set_property -dict [list \
  CONFIG.c_include_sg {0} \
  CONFIG.c_sg_length_width {26} \
  CONFIG.c_addr_width {40} \
  CONFIG.c_m_axi_mm2s_data_width {128} \
  CONFIG.c_m_axis_mm2s_tdata_width {128} \
  CONFIG.c_m_axi_s2mm_data_width {128} \
  CONFIG.c_mm2s_burst_size {16} \
  CONFIG.c_s2mm_burst_size {16} \
] $dma

set fifo [block xilinx.com:ip:axis_data_fifo fifo]
set_property CONFIG.FIFO_DEPTH {512} $fifo

set irqs [block xilinx.com:ip:xlconcat irqs]
set_property CONFIG.NUM_PORTS {2} $irqs

# ------------------------------------------------------------ interfaces
connect_bd_intf_net [get_bd_intf_pins zynq_ps/M_AXI_HPM0_FPD] [get_bd_intf_pins ctrl/S00_AXI]
connect_bd_intf_net [get_bd_intf_pins ctrl/M00_AXI]      [get_bd_intf_pins gpio/S_AXI]
connect_bd_intf_net [get_bd_intf_pins ctrl/M01_AXI]      [get_bd_intf_pins bram_ctrl/S_AXI]
connect_bd_intf_net [get_bd_intf_pins ctrl/M02_AXI]      [get_bd_intf_pins dma/S_AXI_LITE]
connect_bd_intf_net [get_bd_intf_pins bram_ctrl/BRAM_PORTA] [get_bd_intf_pins bram/BRAM_PORTA]
connect_bd_intf_net [get_bd_intf_pins dma/M_AXI_MM2S]    [get_bd_intf_pins data/S00_AXI]
connect_bd_intf_net [get_bd_intf_pins dma/M_AXI_S2MM]    [get_bd_intf_pins data/S01_AXI]
connect_bd_intf_net [get_bd_intf_pins data/M00_AXI]      [get_bd_intf_pins zynq_ps/S_AXI_HP0_FPD]
connect_bd_intf_net [get_bd_intf_pins dma/M_AXIS_MM2S]   [get_bd_intf_pins fifo/S_AXIS]
connect_bd_intf_net [get_bd_intf_pins fifo/M_AXIS]       [get_bd_intf_pins dma/S_AXIS_S2MM]

# ------------------------------------------------------------ one clock, one reset
connect_bd_net [get_bd_pins zynq_ps/pl_clk0] \
  [get_bd_pins zynq_ps/maxihpm0_fpd_aclk] [get_bd_pins zynq_ps/saxihp0_fpd_aclk] \
  [get_bd_pins rst/slowest_sync_clk] [get_bd_pins ctrl/aclk] [get_bd_pins data/aclk] \
  [get_bd_pins gpio/s_axi_aclk] [get_bd_pins bram_ctrl/s_axi_aclk] [get_bd_pins dma/s_axi_lite_aclk] \
  [get_bd_pins dma/m_axi_mm2s_aclk] [get_bd_pins dma/m_axi_s2mm_aclk] [get_bd_pins fifo/s_axis_aclk]
connect_bd_net [get_bd_pins zynq_ps/pl_resetn0] [get_bd_pins rst/ext_reset_in]
connect_bd_net [get_bd_pins rst/peripheral_aresetn] \
  [get_bd_pins ctrl/aresetn] [get_bd_pins data/aresetn] [get_bd_pins gpio/s_axi_aresetn] \
  [get_bd_pins bram_ctrl/s_axi_aresetn] [get_bd_pins dma/axi_resetn] [get_bd_pins fifo/s_axis_aresetn]

# ------------------------------------------------------------ other wires
connect_bd_net [get_bd_pins gpio/gpio_io_o]    [get_bd_pins gpio/gpio2_io_i]
connect_bd_net [get_bd_pins dma/mm2s_introut]  [get_bd_pins irqs/In0]
connect_bd_net [get_bd_pins dma/s2mm_introut]  [get_bd_pins irqs/In1]
connect_bd_net [get_bd_pins irqs/dout]         [get_bd_pins zynq_ps/pl_ps_irq0]

# ------------------------------------------------------------ the address map of the lesson
set cpu [get_bd_addr_spaces zynq_ps/Data]
assign_bd_address -offset 0xA0000000 -range 0x00010000 -target_address_space $cpu [get_bd_addr_segs gpio/S_AXI/Reg] -force
assign_bd_address -offset 0xA0010000 -range 0x00008000 -target_address_space $cpu [get_bd_addr_segs bram_ctrl/S_AXI/Mem0] -force
assign_bd_address -offset 0xA0020000 -range 0x00010000 -target_address_space $cpu [get_bd_addr_segs dma/S_AXI_LITE/Reg] -force
# What is left: the DMA's view of the DDR.
assign_bd_address

validate_bd_design
save_bd_design
write_bd_tcl -force bd.tcl

puts "pl-system-vivado: the block design is valid"
if {$mode ne "bitstream"} {
  exit 0
}

# ------------------------------------------------------------ to a bitstream
set bd [get_files blocks.bd]
make_wrapper -files $bd -top -import
set_property top blocks_wrapper [current_fileset]
update_compile_order -fileset sources_1
launch_runs impl_1 -to_step write_bitstream -jobs 4
wait_on_run impl_1
if {[get_property PROGRESS [get_runs impl_1]] ne "100%"} {
  puts "pl-system-vivado: FAIL, implementation did not finish"
  exit 1
}
open_run impl_1
report_utilization -hierarchical -file utilization.txt
report_timing_summary -file timing.txt
set wns [get_property SLACK [get_timing_paths -setup -max_paths 1 -nworst 1]]
set whs [get_property SLACK [get_timing_paths -hold -max_paths 1 -nworst 1]]
puts "pl-system-vivado: part $part, worst setup slack $wns ns, worst hold slack $whs ns"
if {$wns < 0 || $whs < 0} {
  puts "pl-system-vivado: FAIL, timing is not met (see build/timing.txt)"
  exit 1
}
file copy -force ./blocks/blocks.runs/impl_1/blocks_wrapper.bit blocks.bit
file copy -force ./blocks/blocks.gen/sources_1/bd/blocks/hw_handoff/blocks.hwh blocks.hwh
puts "pl-system-vivado: PASS"
