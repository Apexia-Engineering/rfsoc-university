# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# 230 module 6: implement the packetizer out of context at the CMAC's 322.266 MHz, then
# generate a CMAC core with the settings of PYNQ's base overlay for the RFSoC 4x2, plus RS-FEC.
# Fails if timing is not met. Reports land in build/.

set here [file dirname [file normalize [info script]]]
set pkt  [file join [file dirname $here] packetizer]
set part [expr {[info exists ::env(PART)] ? $::env(PART) : "xczu48dr-ffvg1517-1-e"}]
set src  [expr {[info exists ::env(PKT)] ? $::env(PKT) : "solution"}]
set cmac [expr {[info exists ::env(CMAC)] ? $::env(CMAC) : 1}]

read_verilog -sv $pkt/$src/packetizer.sv
set fd [open clock.xdc w]
puts $fd "create_clock -name clk -period 3.103 \[get_ports clk\]"
close $fd
read_xdc -mode out_of_context clock.xdc

synth_design -top packetizer -part $part -mode out_of_context
opt_design
place_design
phys_opt_design
route_design
report_utilization    -file utilization.txt
report_timing_summary -file timing.txt
set wns [get_property SLACK [get_timing_paths -setup -max_paths 1 -nworst 1]]
puts "packetizer-vivado: part $part, 3.103 ns, worst setup slack $wns ns"
if {$wns < 0} { error "the packetizer misses the CMAC's clock by [expr {-$wns}] ns" }
close_design

if {$cmac} {
  create_project -in_memory -part $part
  create_ip -name cmac_usplus -vendor xilinx.com -library ip -module_name cmac_0 -dir .
  # RFSoC-PYNQ, boards/RFSoC4x2/base/base.tcl. Its INCLUDE_RS_FEC is 0; short copper and SR4 optics need 1.
  set_property -dict [list \
    CONFIG.CMAC_CAUI4_MODE {1} \
    CONFIG.NUM_LANES {4x25} \
    CONFIG.GT_REF_CLK_FREQ {156.25} \
    CONFIG.USER_INTERFACE {AXIS} \
    CONFIG.ENABLE_AXI_INTERFACE {1} \
    CONFIG.INCLUDE_STATISTICS_COUNTERS {1} \
    CONFIG.INCLUDE_RS_FEC {1} \
    CONFIG.TX_FLOW_CONTROL {0} \
    CONFIG.RX_FLOW_CONTROL {0} \
  ] [get_ips cmac_0]
  if {[string match "*ffvg1517*" $part]} {
    set_property -dict [list CONFIG.CMAC_CORE_SELECT {CMACE4_X0Y0} CONFIG.GT_GROUP_SELECT {X0Y4~X0Y7}] [get_ips cmac_0]
  }
  generate_target all [get_ips cmac_0]
  puts "packetizer-vivado: generated cmac_0"
}
