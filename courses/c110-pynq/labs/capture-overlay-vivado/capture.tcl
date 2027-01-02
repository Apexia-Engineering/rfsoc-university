# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# 110 module 9: change one receiver channel of the RFSoC 4x2 base design into our capture path.
#
# Run it in a copy of RFSoC-PYNQ/boards/RFSoC4x2/base, after `make block_design` has made ./base/base.xpr:
#     vivado -mode batch -source /path/to/capture.tcl
# Every block, pin and net name that is not created here comes from the base design's base.tcl.
#
#   before   rfdc m22/m23 (I, Q, 8 samples a clock) -> packet_generator -> 2 clock converters -> 2 DMAs
#   after    rfdc m22/m23 (I, Q, 1 sample a clock)  -> iq_join -> iq_packetizer -> FIFO -> 1 DMA

set here [file dirname [file normalize [info script]]]
set lab  [file normalize $here/../capture-overlay]

open_project ./base/base.xpr
add_files -norecurse [list $lab/rtl/iq_join.v $lab/rtl/iq_packetizer.v]
import_files -fileset constrs_1 -norecurse $here/capture.xdc
update_compile_order -fileset sources_1
open_bd_design [get_files base.bd]

set rx radio/receiver

# ------------------------------------------------------------------ 1. take out channel 21
foreach pin {S_AXIS_RE S_AXIS_IM S_AXI M_AXI} {
  delete_bd_objs [get_bd_intf_nets -boundary_type upper -of_objects [get_bd_intf_pins $rx/channel_21/$pin]]
}
delete_bd_objs [get_bd_nets -boundary_type upper -of_objects [get_bd_pins $rx/channel_21/irq]]
delete_bd_objs [get_bd_cells $rx/channel_21]

# ------------------------------------------- 2. decimate that converter by 16, one sample a clock
# 4915.2 MSPS / 16 = 307.2 MSPS complex, which is the tile's 307.2 MHz fabric clock exactly.
set_property -dict [list \
  CONFIG.ADC_Decimation_Mode22 {16} \
  CONFIG.ADC_Data_Width22 {1} \
] [get_bd_cells radio/rfdc]

# ------------------------------------------------------------- 3. the new hierarchy, `capture`
current_bd_instance [get_bd_cells $rx]
create_bd_cell -type hier capture
current_bd_instance [get_bd_cells capture]

# The same boundary as the base design's channel_xy, so it drops into the same place.
create_bd_intf_pin -mode Master -vlnv xilinx.com:interface:aximm_rtl:1.0 M_AXI
create_bd_intf_pin -mode Slave  -vlnv xilinx.com:interface:aximm_rtl:1.0 S_AXI
create_bd_intf_pin -mode Slave  -vlnv xilinx.com:interface:axis_rtl:1.0  S_AXIS_RE
create_bd_intf_pin -mode Slave  -vlnv xilinx.com:interface:axis_rtl:1.0  S_AXIS_IM
create_bd_pin -dir O -from 1 -to 0 irq
foreach {clk rst} {m_axis_aclk m_axis_aresetn s_axi_aclk s_axi_aresetn s_axis_aclk s_axis_aresetn} {
  create_bd_pin -dir I -type clk $clk
  create_bd_pin -dir I -type rst $rst
}

create_bd_cell -type module -reference iq_join       iq_join
create_bd_cell -type module -reference iq_packetizer iq_packetizer

# From the converter's clock to the memory side's clock. 2048 beats of 16 bytes: 26.7 us of samples.
set fifo [create_bd_cell -type ip -vlnv xilinx.com:ip:axis_data_fifo:2.0 axis_data_fifo]
set_property -dict [list CONFIG.FIFO_DEPTH {2048} CONFIG.IS_ACLK_ASYNC {1}] $fifo

# As the base design's axi_dma_real, with one 128-bit stream carrying I and Q together.
set dma [create_bd_cell -type ip -vlnv xilinx.com:ip:axi_dma:7.1 axi_dma]
set_property -dict [list \
  CONFIG.c_addr_width {64} \
  CONFIG.c_include_mm2s {0} \
  CONFIG.c_include_sg {0} \
  CONFIG.c_m_axi_s2mm_data_width {128} \
  CONFIG.c_s2mm_burst_size {256} \
  CONFIG.c_sg_length_width {26} \
] $dma

# Control and status words, on the 100 MHz clock that always runs.
set gpio [create_bd_cell -type ip -vlnv xilinx.com:ip:axi_gpio:2.0 control_gpio]
set_property -dict [list \
  CONFIG.C_GPIO_WIDTH {32} \
  CONFIG.C_ALL_OUTPUTS {1} \
  CONFIG.C_IS_DUAL {1} \
  CONFIG.C_GPIO2_WIDTH {32} \
  CONFIG.C_ALL_INPUTS_2 {1} \
] $gpio

create_bd_cell -type ip -vlnv xilinx.com:ip:axi_interconnect:2.1 axi_interconnect_hpm
set_property CONFIG.NUM_MI {2} [get_bd_cells axi_interconnect_hpm]
create_bd_cell -type ip -vlnv xilinx.com:ip:xlconcat:2.1 concat_irq
create_bd_cell -type ip -vlnv xilinx.com:ip:xlconstant:1.1 no_irq
set_property CONFIG.CONST_VAL {0} [get_bd_cells no_irq]

# streams
connect_bd_intf_net [get_bd_intf_pins S_AXIS_RE]             [get_bd_intf_pins iq_join/s_axis_i]
connect_bd_intf_net [get_bd_intf_pins S_AXIS_IM]             [get_bd_intf_pins iq_join/s_axis_q]
connect_bd_intf_net [get_bd_intf_pins iq_join/m0_axis]       [get_bd_intf_pins iq_packetizer/s_axis]
connect_bd_intf_net [get_bd_intf_pins iq_packetizer/m_axis]  [get_bd_intf_pins axis_data_fifo/S_AXIS]
connect_bd_intf_net [get_bd_intf_pins axis_data_fifo/M_AXIS] [get_bd_intf_pins axi_dma/S_AXIS_S2MM]
# memory and registers
connect_bd_intf_net [get_bd_intf_pins axi_dma/M_AXI_S2MM]           [get_bd_intf_pins M_AXI]
connect_bd_intf_net [get_bd_intf_pins S_AXI]                        [get_bd_intf_pins axi_interconnect_hpm/S00_AXI]
connect_bd_intf_net [get_bd_intf_pins axi_interconnect_hpm/M00_AXI] [get_bd_intf_pins axi_dma/S_AXI_LITE]
connect_bd_intf_net [get_bd_intf_pins axi_interconnect_hpm/M01_AXI] [get_bd_intf_pins control_gpio/S_AXI]
connect_bd_net [get_bd_pins control_gpio/gpio_io_o]   [get_bd_pins iq_packetizer/control]
connect_bd_net [get_bd_pins iq_packetizer/status]     [get_bd_pins control_gpio/gpio2_io_i]
connect_bd_net [get_bd_pins axi_dma/s2mm_introut]     [get_bd_pins concat_irq/In0]
connect_bd_net [get_bd_pins no_irq/dout]              [get_bd_pins concat_irq/In1]
connect_bd_net [get_bd_pins concat_irq/dout]          [get_bd_pins irq]
# clocks and resets: converter side, memory side, registers
connect_bd_net [get_bd_pins s_axis_aclk]    [get_bd_pins iq_join/aclk]    [get_bd_pins iq_packetizer/aclk]    [get_bd_pins axis_data_fifo/s_axis_aclk]
connect_bd_net [get_bd_pins s_axis_aresetn] [get_bd_pins iq_join/aresetn] [get_bd_pins iq_packetizer/aresetn] [get_bd_pins axis_data_fifo/s_axis_aresetn]
connect_bd_net [get_bd_pins m_axis_aclk]    [get_bd_pins axis_data_fifo/m_axis_aclk] [get_bd_pins axi_dma/m_axi_s2mm_aclk] [get_bd_pins axi_dma/s_axi_lite_aclk] [get_bd_pins axi_interconnect_hpm/M00_ACLK]
connect_bd_net [get_bd_pins m_axis_aresetn] [get_bd_pins axi_dma/axi_resetn] [get_bd_pins axi_interconnect_hpm/M00_ARESETN]
connect_bd_net [get_bd_pins s_axi_aclk]     [get_bd_pins control_gpio/s_axi_aclk]    [get_bd_pins axi_interconnect_hpm/ACLK]    [get_bd_pins axi_interconnect_hpm/S00_ACLK]    [get_bd_pins axi_interconnect_hpm/M01_ACLK]
connect_bd_net [get_bd_pins s_axi_aresetn]  [get_bd_pins control_gpio/s_axi_aresetn] [get_bd_pins axi_interconnect_hpm/ARESETN] [get_bd_pins axi_interconnect_hpm/S00_ARESETN] [get_bd_pins axi_interconnect_hpm/M01_ARESETN]

# ------------------------------------------------------- 4. connect it where channel_21 was
current_bd_instance [get_bd_cells /$rx]
connect_bd_intf_net [get_bd_intf_pins S_AXIS_ADC_21_RE]             [get_bd_intf_pins capture/S_AXIS_RE]
connect_bd_intf_net [get_bd_intf_pins S_AXIS_ADC_21_IM]             [get_bd_intf_pins capture/S_AXIS_IM]
connect_bd_intf_net [get_bd_intf_pins axi_interconnect_hpm/M03_AXI] [get_bd_intf_pins capture/S_AXI]
connect_bd_intf_net [get_bd_intf_pins capture/M_AXI]                [get_bd_intf_pins axi_interconnect_hps/S03_AXI]
connect_bd_net [get_bd_pins capture/irq] [get_bd_pins concat_irq/In3]
connect_bd_net [get_bd_pins s_axi_aclk]     [get_bd_pins capture/s_axi_aclk]
connect_bd_net [get_bd_pins s_axi_aresetn]  [get_bd_pins capture/s_axi_aresetn]
connect_bd_net [get_bd_pins m_axis_aclk]    [get_bd_pins capture/m_axis_aclk]
connect_bd_net [get_bd_pins m_axis_aresetn] [get_bd_pins capture/m_axis_aresetn]
connect_bd_net [get_bd_pins clk_adc2]       [get_bd_pins capture/s_axis_aclk]
connect_bd_net [get_bd_pins proc_sys_reset_adc2/peripheral_aresetn] [get_bd_pins capture/s_axis_aresetn]
current_bd_instance /

# ------------------------------------------------------------- 5. addresses channel_21 left free
set ps_data [get_bd_addr_spaces zynq_ultra_ps_e_0/Data]
assign_bd_address -offset 0xB0090000 -range 0x00010000 -target_address_space $ps_data [get_bd_addr_segs $rx/capture/axi_dma/S_AXI_LITE/Reg] -force
assign_bd_address -offset 0xB00A0000 -range 0x00010000 -target_address_space $ps_data [get_bd_addr_segs $rx/capture/control_gpio/S_AXI/Reg] -force
# The DMA may write to both halves of the DDR, and nowhere else.
set dma_space [get_bd_addr_spaces $rx/capture/axi_dma/Data_S2MM]
assign_bd_address -offset 0x00000000 -range 0x80000000 -target_address_space $dma_space [get_bd_addr_segs zynq_ultra_ps_e_0/SAXIGP4/HP2_DDR_LOW] -force
assign_bd_address -offset 0x000800000000 -range 0x000800000000 -target_address_space $dma_space [get_bd_addr_segs zynq_ultra_ps_e_0/SAXIGP4/HP2_DDR_HIGH] -force
exclude_bd_addr_seg -offset 0xFF000000 -range 0x01000000 -target_address_space $dma_space [get_bd_addr_segs zynq_ultra_ps_e_0/SAXIGP4/HP2_LPS_OCM]

validate_bd_design
save_bd_design
close_project
