# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# The RF design of course 120 with one block changed: the HLS kernel in place of the RTL core.
#   vivado -mode batch -source ../build.tcl        (run it in build/, after make ip)
#
# Everything else, the converter, the player, the clocks and the address map, comes from
# ../../c120-vivado-rtl/labs/rf-build, so the two analyzers can be compared on equal terms.
# The new block keeps the old name, spectrum_core, and so the driver finds it.

set here_140 [file dirname [file normalize [info script]]]
set ::env(STOP) design
source $here_140/../../../c120-vivado-rtl/labs/rf-build/scripts/build.tcl
# The procedures ip, wire, bus, setting, say and fail come from that script.

# ------------------------------------------------------------------ 1. the kernel as an IP
set_property ip_repo_paths [file normalize $here_140/build/spectrum_hls] [current_project]
update_ip_catalog
set kernel [get_ipdefs -filter {VLNV =~ "*:spectrum_hls:*"}]
if {[llength $kernel] != 1} { fail "expected one spectrum_hls in the IP catalog, found [llength $kernel]. Run make ip first" }

# ------------------------------------------------------------------ 2. out with the old, in with the new
# The nets that only served the old core go first, so that no loose end stays on the bus or on irqs/In1.
delete_bd_objs [get_bd_intf_nets -of_objects [get_bd_intf_pins spectrum_core/s_axi]]
delete_bd_objs [get_bd_nets -of_objects [get_bd_pins {spectrum_core/irq zero/dout}]]
delete_bd_objs [get_bd_cells spectrum_core] [get_bd_cells zero]
create_bd_cell -type ip -vlnv $kernel spectrum_core

wire rfdc/clk_adc2               spectrum_core/ap_clk
wire rst_rf/peripheral_aresetn   spectrum_core/ap_rst_n
bus  ctrl_bus/M02_AXI            spectrum_core/s_axi_control
wire spectrum_core/interrupt     irqs/In1

# iq_select gives one 32-bit word and a valid. The kernel wants two streams, like the converter's own.
# Their TREADY pins stay open: nothing in front of the kernel could wait anyway.
foreach {name from to} {i 15 0  q 31 16} {
  ip xlslice 1.0 take_$name CONFIG.DIN_WIDTH {32} CONFIG.DIN_FROM $from CONFIG.DIN_TO $to
  wire iq_select/iq        take_$name/Din
  wire take_$name/Dout     spectrum_core/s_axis_${name}_TDATA
  wire iq_select/iq_valid  spectrum_core/s_axis_${name}_TVALID
}

assign_bd_address -offset 0xA0020000 -range 64K -target_address_space [get_bd_addr_spaces ps/Data] \
  [get_bd_addr_segs spectrum_core/s_axi_control/Reg] -force

validate_bd_design
save_bd_design
update_compile_order -fileset sources_1      ;# the ports are the same, so the old wrapper still fits

# ------------------------------------------------------------------ 3. build, and look at the numbers
foreach {run more} {synth_1 {} impl_1 {-to_step write_bitstream}} {
  # The same strategy as course 120, or the two cores are not compared on equal terms.
  if {$run eq "impl_1"} { set_property strategy Performance_ExplorePostRoutePhysOpt [get_runs impl_1] }
  launch_runs $run {*}$more -jobs [setting JOBS 4]
  wait_on_run $run
  if {[get_property PROGRESS [get_runs $run]] ne "100%"} { fail "$run stopped: [get_property STATUS [get_runs $run]]" }
}
open_run impl_1
report_timing_summary -file timing.txt
report_utilization -hierarchical -file utilization.txt
set setup [get_property SLACK [get_timing_paths -setup -max_paths 1]]
set hold  [get_property SLACK [get_timing_paths -hold  -max_paths 1]]
say "worst setup slack $setup ns, worst hold slack $hold ns"
if {$setup < 0 || $hold < 0} { fail "timing is not met. Nothing you measure with this bitstream means anything" }

file copy -force rf/rf.runs/impl_1/rf_wrapper.bit rf.bit
file copy -force rf/rf.gen/sources_1/bd/rf/hw_handoff/rf.hwh rf.hwh
say "wrote rf.bit and rf.hwh. The kernel is the row spectrum_core in utilization.txt"
