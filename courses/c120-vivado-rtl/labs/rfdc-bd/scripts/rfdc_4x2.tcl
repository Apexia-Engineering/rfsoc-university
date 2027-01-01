# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# The RF Data Converter of the RFSoC 4x2: four ADCs and two DACs at 4915.2 MSPS, complex,
# rate change 16, one complex sample per 307.2 MHz clock. RFSoC University, 120 module 9.
#
#   vivado -mode batch -source rfdc_4x2.tcl -tclargs /path/to/board_files
#
# It builds the block design, validates it, and then reads back the stream clock that the IP
# worked out for each tile. It stops with an error if that is not 307.2 MHz.
# Port types and names follow AMD's base overlay for the same board.

if { $argc > 0 } { set_param board.repoPaths [lindex $argv 0] }
create_project -force rfdc_4x2 ./rfdc_4x2 -part xczu48dr-ffvg1517-2-e
set_property BOARD_PART realdigital.org:rfsoc4x2:part0:1.0 [current_project]
create_bd_design rfdc_4x2

# The newest version of an IP core in this Vivado, so the script carries no version numbers.
proc ip { name } {
  return [get_ipdefs -filter "VLNV =~ xilinx.com:ip:${name}:* && UPGRADE_VERSIONS == \"\""]
}

# ------------------------------------------------------------------ processor: pl_clk0 at 100 MHz
set ps [create_bd_cell -type ip -vlnv [ip zynq_ultra_ps_e] ps]
apply_bd_automation -rule xilinx.com:bd_rule:zynq_ultra_ps_e -config {apply_board_preset "1"} $ps
set_property -dict [list \
  CONFIG.PSU__USE__M_AXI_GP0 {1} \
  CONFIG.PSU__USE__M_AXI_GP1 {0} \
  CONFIG.PSU__USE__M_AXI_GP2 {0} \
  CONFIG.PSU__FPGA_PL0_ENABLE {1} \
  CONFIG.PSU__CRL_APB__PL0_REF_CTRL__FREQMHZ {100} \
] $ps

# ------------------------------------------------------------------ the converters
set rfdc [create_bd_cell -type ip -vlnv [ip usp_rf_data_converter] rfdc]
set_property -dict [list \
  CONFIG.Axiclk_Freq {100.0} \
  CONFIG.ADC0_Sampling_Rate {4.9152} \
  CONFIG.ADC0_PLL_Enable {true} \
  CONFIG.ADC0_Refclk_Freq {491.520} \
  CONFIG.ADC0_Outclk_Freq {307.200} \
  CONFIG.ADC2_Sampling_Rate {4.9152} \
  CONFIG.ADC2_PLL_Enable {true} \
  CONFIG.ADC2_Refclk_Freq {491.520} \
  CONFIG.ADC2_Outclk_Freq {307.200} \
  CONFIG.ADC_Slice00_Enable {true} \
  CONFIG.ADC_Data_Width00 {1} \
  CONFIG.ADC_Data_Type00 {1} \
  CONFIG.ADC_Decimation_Mode00 {16} \
  CONFIG.ADC_Mixer_Type00 {2} \
  CONFIG.ADC_Mixer_Mode00 {0} \
  CONFIG.ADC_NCO_Freq00 {-1.2288} \
  CONFIG.ADC_Slice02_Enable {true} \
  CONFIG.ADC_Data_Width02 {1} \
  CONFIG.ADC_Data_Type02 {1} \
  CONFIG.ADC_Decimation_Mode02 {16} \
  CONFIG.ADC_Mixer_Type02 {2} \
  CONFIG.ADC_Mixer_Mode02 {0} \
  CONFIG.ADC_NCO_Freq02 {-1.2288} \
  CONFIG.ADC_Slice20_Enable {true} \
  CONFIG.ADC_Data_Width20 {1} \
  CONFIG.ADC_Data_Type20 {1} \
  CONFIG.ADC_Decimation_Mode20 {16} \
  CONFIG.ADC_Mixer_Type20 {2} \
  CONFIG.ADC_Mixer_Mode20 {0} \
  CONFIG.ADC_NCO_Freq20 {-1.2288} \
  CONFIG.ADC_Slice22_Enable {true} \
  CONFIG.ADC_Data_Width22 {1} \
  CONFIG.ADC_Data_Type22 {1} \
  CONFIG.ADC_Decimation_Mode22 {16} \
  CONFIG.ADC_Mixer_Type22 {2} \
  CONFIG.ADC_Mixer_Mode22 {0} \
  CONFIG.ADC_NCO_Freq22 {-1.2288} \
  CONFIG.DAC0_Sampling_Rate {4.9152} \
  CONFIG.DAC0_PLL_Enable {true} \
  CONFIG.DAC0_Refclk_Freq {491.520} \
  CONFIG.DAC0_Outclk_Freq {307.200} \
  CONFIG.DAC2_Sampling_Rate {4.9152} \
  CONFIG.DAC2_PLL_Enable {true} \
  CONFIG.DAC2_Refclk_Freq {491.520} \
  CONFIG.DAC2_Outclk_Freq {307.200} \
  CONFIG.DAC_Slice00_Enable {true} \
  CONFIG.DAC_Slice02_Enable {false} \
  CONFIG.DAC_Data_Width00 {2} \
  CONFIG.DAC_Interpolation_Mode00 {16} \
  CONFIG.DAC_Mixer_Type00 {2} \
  CONFIG.DAC_Mixer_Mode00 {0} \
  CONFIG.DAC_NCO_Freq00 {1.2288} \
  CONFIG.DAC_Slice20_Enable {true} \
  CONFIG.DAC_Data_Width20 {2} \
  CONFIG.DAC_Interpolation_Mode20 {16} \
  CONFIG.DAC_Mixer_Type20 {2} \
  CONFIG.DAC_Mixer_Mode20 {0} \
  CONFIG.DAC_NCO_Freq20 {1.2288} \
] $rfdc

# ------------------------------------------------------------------ pins that leave the chip
# These sit on fixed package pins. They need no PACKAGE_PIN constraint.
foreach clk {adc0_clk adc2_clk dac0_clk dac2_clk} {
  create_bd_intf_port -mode Slave -vlnv xilinx.com:interface:diff_clock_rtl:1.0 $clk
  set_property CONFIG.FREQ_HZ {491520000.0} [get_bd_intf_ports $clk]
  connect_bd_intf_net [get_bd_intf_ports $clk] [get_bd_intf_pins rfdc/$clk]
}
create_bd_intf_port -mode Slave -vlnv xilinx.com:display_usp_rf_data_converter:diff_pins_rtl:1.0 sysref_in
connect_bd_intf_net [get_bd_intf_ports sysref_in] [get_bd_intf_pins rfdc/sysref_in]
foreach pin {vin0_01 vin0_23 vin2_01 vin2_23} {
  create_bd_intf_port -mode Slave -vlnv xilinx.com:interface:diff_analog_io_rtl:1.0 $pin
  connect_bd_intf_net [get_bd_intf_ports $pin] [get_bd_intf_pins rfdc/$pin]
}
foreach pin {vout00 vout20} {
  create_bd_intf_port -mode Master -vlnv xilinx.com:interface:diff_analog_io_rtl:1.0 $pin
  connect_bd_intf_net [get_bd_intf_ports $pin] [get_bd_intf_pins rfdc/$pin]
}

# ------------------------------------------------------------------ registers
set sc [create_bd_cell -type ip -vlnv [ip smartconnect] smartconnect_regs]
set_property CONFIG.NUM_SI {1} $sc
set rst [create_bd_cell -type ip -vlnv [ip proc_sys_reset] rst_axi]
connect_bd_intf_net [get_bd_intf_pins ps/M_AXI_HPM0_FPD] [get_bd_intf_pins smartconnect_regs/S00_AXI]
connect_bd_intf_net [get_bd_intf_pins smartconnect_regs/M00_AXI] [get_bd_intf_pins rfdc/s_axi]
connect_bd_net [get_bd_pins ps/pl_clk0] [get_bd_pins ps/maxihpm0_fpd_aclk] [get_bd_pins smartconnect_regs/aclk] \
  [get_bd_pins rfdc/s_axi_aclk] [get_bd_pins rst_axi/slowest_sync_clk]
connect_bd_net [get_bd_pins ps/pl_resetn0] [get_bd_pins rst_axi/ext_reset_in]
connect_bd_net [get_bd_pins rst_axi/peripheral_aresetn] [get_bd_pins smartconnect_regs/aresetn] \
  [get_bd_pins rfdc/s_axi_aresetn]

# ------------------------------------------------------------------ one clock and one reset per tile
foreach {tile bus} {adc0 m0 adc2 m2 dac0 s0 dac2 s2} {
  create_bd_cell -type ip -vlnv [ip proc_sys_reset] rst_$tile
  connect_bd_net [get_bd_pins rfdc/clk_$tile] [get_bd_pins rfdc/${bus}_axis_aclk] [get_bd_pins rst_$tile/slowest_sync_clk]
  connect_bd_net [get_bd_pins ps/pl_resetn0] [get_bd_pins rst_$tile/ext_reset_in]
  connect_bd_net [get_bd_pins rst_$tile/peripheral_aresetn] [get_bd_pins rfdc/${bus}_axis_aresetn]
}

# The streams stay open here: modules 11 and 12 connect them.
assign_bd_address -offset 0xA0000000 -range 0x00040000 -target_address_space [get_bd_addr_spaces ps/Data] \
  [get_bd_addr_segs rfdc/s_axi/Reg]
validate_bd_design
save_bd_design

# ------------------------------------------------------------------ ask the IP
set failed 0
foreach tile {ADC0 ADC2 DAC0 DAC2} {
  set mhz [get_property CONFIG.${tile}_Fabric_Freq $rfdc]
  puts "RESULT $tile stream clock $mhz MHz"
  if { abs($mhz - 307.2) > 0.001 } { set failed 1 }
}
if { $failed } {
  puts "RESULT FAIL: a tile wants a stream clock other than 307.2 MHz"
  exit 1
}
puts "RESULT PASS"
exit 0
