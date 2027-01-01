# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# The RF design of 120 modules 11 to 15 for the RFSoC 4x2, from an empty folder to rf.bit, rf.hwh
# and rf.xsa.    vivado -mode batch -source ../scripts/build.tcl        (run it in build/)
#
#   ADC_A, ADC_B -> RFDC, decimate by 16 -> iq_select -+-> spectrum_core (the shared capstone core)
#                                                      +-> axis_capture -> FIFO -> AXI DMA -> PS DDR
#   waveform_ram -> dac_player -> RFDC, interpolate by 16 -> DAC_A
#
#   Three clocks:  clk100  from the PS, always there: build_info and the bus
#                  clk300  from the PS: the DMA and the memory port
#                  clk_rf  from ADC tile 226, 307.2 MHz: every sample, in and out
#
# Settings, from the environment:
#   SRC    solution (default) or rtl: whose axis_capture and dac_player to build
#   HDL    v (default) or vhdl: in which language. Everything else in the design is Verilog
#   PART   default xczu48dr-ffvg1517-2-e, the part in Real Digital's board file
#   STOP   design: stop when the block design is finished, to look at it
#   JOBS   how many runs at once (default 4)

proc setting {name default} {
  if {[info exists ::env($name)] && $::env($name) ne ""} { return $::env($name) }
  return $default
}
proc say  {text} { puts "rf-build: $text" }
proc fail {text} { puts "rf-build: FAIL, $text"; exit 1 }

set here [file dirname [file normalize [info script]]]
set lab  [file normalize $here/..]
set labs [file normalize $lab/..]
set core [file normalize $labs/../../../capstone/rtl]
set src  [setting SRC solution]
set ext  [expr {[setting HDL v] eq "vhdl" ? "vhd" : "v"}]
set part [setting PART xczu48dr-ffvg1517-2-e]

# ------------------------------------------------------------------ 1. project and sources
create_project -force rf ./rf -part $part
set_property board_part realdigital.org:rfsoc4x2:part0:1.0 [current_project]
add_files -norecurse {*}[concat \
  [glob $core/*.sv] $core/spectrum_core.v \
  $labs/build-info/hdl/axil_slave.v $labs/build-info/hdl/clock_meter.v $labs/build-info/hdl/build_info.v \
  $labs/capstone/hdl/iq_select.v $labs/capstone/hdl/rf_ctrl.v \
  $labs/capture/$src/axis_capture.$ext $labs/dac-player/$src/dac_player.$ext $labs/dac-player/rtl/waveform_ram.v \
  $lab/usr_access.v]
add_files -fileset constrs_1 -norecurse $lab/constraints/rf.xdc
update_compile_order -fileset sources_1

# The commit this build comes from. A build from a dirty tree can never be made again, so it says so.
if {[catch {exec git -C $lab rev-parse --short=8 HEAD} hash]} { set hash 00000000 }
set dirty 1
catch { set dirty [expr {[exec git -C $lab status --porcelain --untracked-files=no] ne ""}] }
say "axis_capture and dac_player from $src/, .$ext"
say "commit $hash, [expr {$dirty ? "with uncommitted changes" : "clean"}]"

# --------------------------------------------------------------------------- 2. the blocks
create_bd_design rf
proc ip {type version name args} {
  set c [create_bd_cell -type ip -vlnv xilinx.com:ip:$type:$version $name]
  if {[llength $args]} { set_property -dict $args $c }
  return $c
}
proc mod {name args} {
  set c [create_bd_cell -type module -reference $name $name]
  if {[llength $args]} { set_property -dict $args $c }
  return $c
}
proc wire {args} { connect_bd_net {*}[lmap p $args { get_bd_pins $p }] }
proc bus  {a b}  { connect_bd_intf_net [get_bd_intf_pins $a] [get_bd_intf_pins $b] }

set ps [ip zynq_ultra_ps_e 3.5 ps]
apply_bd_automation -rule xilinx.com:bd_rule:zynq_ultra_ps_e -config {apply_board_preset "1"} $ps
set_property -dict [list \
  CONFIG.PSU__USE__M_AXI_GP0 {1} CONFIG.PSU__USE__M_AXI_GP1 {0} CONFIG.PSU__USE__M_AXI_GP2 {0} \
  CONFIG.PSU__USE__S_AXI_GP2 {1} CONFIG.PSU__SAXIGP2__DATA_WIDTH {128} \
  CONFIG.PSU__FPGA_PL0_ENABLE {1} CONFIG.PSU__CRL_APB__PL0_REF_CTRL__FREQMHZ {100} \
  CONFIG.PSU__FPGA_PL1_ENABLE {1} CONFIG.PSU__CRL_APB__PL1_REF_CTRL__FREQMHZ {300} \
  CONFIG.PSU__USE__IRQ0 {1} \
] $ps

# ADC tile 226 is tile 2, slices 20 and 22 are its lower and upper converter: ADC_B and ADC_A.
# DAC tile 230 is tile 2 as well, and its slice 20 is DAC_A.
ip usp_rf_data_converter 2.6 rfdc \
  CONFIG.ADC2_PLL_Enable {true} CONFIG.ADC2_Refclk_Freq {491.520} CONFIG.ADC2_Sampling_Rate {4.9152} \
  CONFIG.ADC2_Outclk_Freq {307.200} \
  CONFIG.ADC_Slice00_Enable {false} CONFIG.ADC_Slice20_Enable {true} CONFIG.ADC_Slice22_Enable {true} \
  CONFIG.ADC_Data_Type20 {1} CONFIG.ADC_Decimation_Mode20 {16} CONFIG.ADC_Data_Width20 {1} \
  CONFIG.ADC_Mixer_Type20 {2} CONFIG.ADC_Mixer_Mode20 {0} \
  CONFIG.ADC_Data_Type22 {1} CONFIG.ADC_Decimation_Mode22 {16} CONFIG.ADC_Data_Width22 {1} \
  CONFIG.ADC_Mixer_Type22 {2} CONFIG.ADC_Mixer_Mode22 {0} \
  CONFIG.DAC2_PLL_Enable {true} CONFIG.DAC2_Refclk_Freq {491.520} CONFIG.DAC2_Sampling_Rate {4.9152} \
  CONFIG.DAC2_Outclk_Freq {307.200} \
  CONFIG.DAC_Slice20_Enable {true} CONFIG.DAC_Interpolation_Mode20 {16} CONFIG.DAC_Data_Width20 {2} \
  CONFIG.DAC_Mixer_Type20 {2} CONFIG.DAC_Mixer_Mode20 {0}

ip proc_sys_reset 5.0 rst100
ip proc_sys_reset 5.0 rst300
ip proc_sys_reset 5.0 rst_rf
ip smartconnect 1.0 ctrl_bus CONFIG.NUM_SI {1} CONFIG.NUM_MI {6} CONFIG.NUM_CLKS {3}
ip smartconnect 1.0 mem_bus  CONFIG.NUM_SI {1} CONFIG.NUM_MI {1}

mod build_info CONFIG.GIT_HASH 0x$hash CONFIG.DIRTY $dirty
mod usr_access
mod rf_ctrl
mod iq_select
mod spectrum_core
mod axis_capture CONFIG.WIDTH {32}
mod dac_player CONFIG.WIDTH {32} CONFIG.ADDR_WIDTH {14} CONFIG.READ_LATENCY {2}
mod waveform_ram CONFIG.ADDR_WIDTH {14}

ip axi_bram_ctrl 4.1 wave_ctrl CONFIG.SINGLE_PORT_BRAM {1} CONFIG.DATA_WIDTH {32}
# Four samples of 4 bytes make one 16-byte beat. 4096 beats are 53 us of signal, see module 11.
ip axis_dwidth_converter 1.1 widen \
  CONFIG.S_TDATA_NUM_BYTES {4} CONFIG.M_TDATA_NUM_BYTES {16} CONFIG.HAS_TLAST {1} CONFIG.HAS_MI_TKEEP {1}
ip axis_data_fifo 2.0 cap_fifo CONFIG.FIFO_DEPTH {4096} CONFIG.IS_ACLK_ASYNC {1}
ip axi_dma 7.1 axi_dma \
  CONFIG.c_include_mm2s {0} CONFIG.c_include_sg {0} CONFIG.c_addr_width {64} \
  CONFIG.c_m_axi_s2mm_data_width {128} CONFIG.c_s2mm_burst_size {256} CONFIG.c_sg_length_width {26}
ip xlconcat 2.1 irqs CONFIG.NUM_PORTS {2}

# --------------------------------------------------------------------- 3. clocks and resets
wire ps/pl_clk0 ps/maxihpm0_fpd_aclk rst100/slowest_sync_clk ctrl_bus/aclk rfdc/s_axi_aclk \
     build_info/aclk wave_ctrl/s_axi_aclk
wire ps/pl_clk1 ps/saxihp0_fpd_aclk rst300/slowest_sync_clk ctrl_bus/aclk2 mem_bus/aclk \
     axi_dma/s_axi_lite_aclk axi_dma/m_axi_s2mm_aclk cap_fifo/m_axis_aclk
# One clock for everything that carries samples, the DAC's stream included. Both tiles divide the
# same 491.52 MHz reference, so this clock cannot drift against the DAC.
wire rfdc/clk_adc2 rfdc/m2_axis_aclk rfdc/s2_axis_aclk rst_rf/slowest_sync_clk ctrl_bus/aclk1 \
     rf_ctrl/aclk iq_select/aclk spectrum_core/aclk axis_capture/aclk widen/aclk cap_fifo/s_axis_aclk \
     dac_player/aclk waveform_ram/b_clk build_info/adc_clk
wire rfdc/clk_dac2 build_info/dac_clk

wire ps/pl_resetn0 rst100/ext_reset_in rst300/ext_reset_in rst_rf/ext_reset_in
wire rst100/interconnect_aresetn ctrl_bus/aresetn
wire rst300/interconnect_aresetn mem_bus/aresetn
wire rst100/peripheral_aresetn rfdc/s_axi_aresetn build_info/aresetn wave_ctrl/s_axi_aresetn
wire rst300/peripheral_aresetn axi_dma/axi_resetn
wire rst_rf/peripheral_aresetn rfdc/m2_axis_aresetn rfdc/s2_axis_aresetn rf_ctrl/aresetn iq_select/aresetn \
     spectrum_core/aresetn axis_capture/aresetn widen/aresetn cap_fifo/s_axis_aresetn dac_player/aresetn

# ------------------------------------------------------------------- 4. samples, in and out
bus rfdc/m22_axis iq_select/s_axis_a_i
bus rfdc/m23_axis iq_select/s_axis_a_q
bus rfdc/m20_axis iq_select/s_axis_b_i
bus rfdc/m21_axis iq_select/s_axis_b_q
wire iq_select/iq       spectrum_core/s_axis_tdata  axis_capture/s_axis_tdata
wire iq_select/iq_valid spectrum_core/s_axis_tvalid axis_capture/s_axis_tvalid
bus axis_capture/m_axis widen/S_AXIS
bus widen/M_AXIS        cap_fifo/S_AXIS
bus cap_fifo/M_AXIS     axi_dma/S_AXIS_S2MM
bus axi_dma/M_AXI_S2MM  mem_bus/S00_AXI
bus mem_bus/M00_AXI     ps/S_AXI_HP0_FPD
bus wave_ctrl/BRAM_PORTA waveform_ram/BRAM_A
wire dac_player/ram_en   waveform_ram/b_en
wire dac_player/ram_addr waveform_ram/b_addr
wire waveform_ram/b_data dac_player/ram_data
bus dac_player/m_axis    rfdc/s20_axis

# ----------------------------------------------------------------- 5. control, flags, interrupts
bus ps/M_AXI_HPM0_FPD ctrl_bus/S00_AXI
bus ctrl_bus/M00_AXI build_info/s_axi
bus ctrl_bus/M01_AXI rf_ctrl/s_axi
bus ctrl_bus/M02_AXI spectrum_core/s_axi
bus ctrl_bus/M03_AXI wave_ctrl/S_AXI
bus ctrl_bus/M04_AXI axi_dma/S_AXI_LITE
bus ctrl_bus/M05_AXI rfdc/s_axi
wire usr_access/stamp         build_info/stamp
wire rf_ctrl/play             dac_player/enable
wire rf_ctrl/play_last        dac_player/last
wire rf_ctrl/pick_b           iq_select/pick_b
wire rf_ctrl/trig_en          axis_capture/trig_en
wire rf_ctrl/cap_beats        axis_capture/beats
wire rf_ctrl/cap_arm          axis_capture/arm
wire dac_player/loop_start    axis_capture/trig
wire axis_capture/busy        rf_ctrl/cap_busy
wire axis_capture/done        rf_ctrl/cap_done
wire axis_capture/overflow    rf_ctrl/cap_overflow
wire axis_capture/gap         rf_ctrl/cap_gap
# Nothing in front of the analyzer can lose a sample, so its overflow input stays at 0.
ip xlconstant 1.1 zero CONFIG.CONST_VAL {0}
wire zero/dout                spectrum_core/overflow_in
wire axi_dma/s2mm_introut     irqs/In0
wire spectrum_core/irq        irqs/In1
wire irqs/dout                ps/pl_ps_irq0

# --------------------------------------------------------------------- 6. pins and addresses
foreach {name mode type} {
  adc2_clk  Slave  xilinx.com:interface:diff_clock_rtl:1.0
  dac2_clk  Slave  xilinx.com:interface:diff_clock_rtl:1.0
  sysref_in Slave  xilinx.com:display_usp_rf_data_converter:diff_pins_rtl:1.0
  vin2_01   Slave  xilinx.com:interface:diff_analog_io_rtl:1.0
  vin2_23   Slave  xilinx.com:interface:diff_analog_io_rtl:1.0
  vout20    Master xilinx.com:interface:diff_analog_io_rtl:1.0
} {
  create_bd_intf_port -mode $mode -vlnv $type $name
  connect_bd_intf_net [get_bd_intf_ports $name] [get_bd_intf_pins rfdc/$name]
}
set_property CONFIG.FREQ_HZ 491520000 [get_bd_intf_ports adc2_clk]
set_property CONFIG.FREQ_HZ 491520000 [get_bd_intf_ports dac2_clk]

set cpu [get_bd_addr_spaces ps/Data]
foreach {seg offset range} {
  build_info/s_axi/reg0       0xA0000000 64K
  rf_ctrl/s_axi/reg0          0xA0010000 64K
  spectrum_core/s_axi/reg0    0xA0020000 64K
  wave_ctrl/S_AXI/Mem0        0xA0030000 64K
  axi_dma/S_AXI_LITE/Reg      0xA0040000 64K
  rfdc/s_axi/Reg              0xA0080000 256K
} {
  assign_bd_address -offset $offset -range $range -target_address_space $cpu [get_bd_addr_segs $seg] -force
}
# The DMA may write to DDR, both halves of it, and to nothing else.
assign_bd_address -target_address_space [get_bd_addr_spaces axi_dma/Data_S2MM] [get_bd_addr_segs ps/SAXIGP2/HP0_DDR_*]
exclude_bd_addr_seg -target_address_space [get_bd_addr_spaces axi_dma/Data_S2MM] [get_bd_addr_segs ps/SAXIGP2/HP0_LPS_OCM]

validate_bd_design
save_bd_design
make_wrapper -files [get_files rf.bd] -top -import
set_property top rf_wrapper [current_fileset]
update_compile_order -fileset sources_1
if {[setting STOP ""] eq "design"} { say "stopped after the block design, as asked"; return }

# ------------------------------------------------------------------ 7. build, and look before you leap
foreach {run more} {synth_1 {} impl_1 {-to_step write_bitstream}} {
  if {$run eq "impl_1"} { set_property strategy Performance_ExplorePostRoutePhysOpt [get_runs impl_1] }
  launch_runs $run {*}$more -jobs [setting JOBS 4]
  wait_on_run $run
  if {[get_property PROGRESS [get_runs $run]] ne "100%"} { fail "$run stopped: [get_property STATUS [get_runs $run]]" }
}
open_run impl_1
report_timing_summary -file timing.txt
report_methodology    -file methodology.txt
report_cdc -details   -file cdc.txt
report_clock_interaction -file clock_interaction.txt
report_utilization    -file utilization.txt

set setup [get_property SLACK [get_timing_paths -setup -max_paths 1]]
set hold  [get_property SLACK [get_timing_paths -hold  -max_paths 1]]
say "worst setup slack $setup ns, worst hold slack $hold ns"
if {$setup < 0 || $hold < 0} { fail "timing is not met. Nothing you measure with this bitstream means anything" }

# ------------------------------------------------------------------------------ 8. hand over
file copy -force rf/rf.runs/impl_1/rf_wrapper.bit rf.bit
file copy -force rf/rf.gen/sources_1/bd/rf/hw_handoff/rf.hwh rf.hwh
write_hw_platform -fixed -force -include_bit -file rf.xsa
say "wrote rf.bit, rf.hwh and rf.xsa. Now read methodology.txt and cdc.txt (module 13)"
