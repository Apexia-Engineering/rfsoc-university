# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# level_trigger by itself, yours and the reference, placed and routed at two clocks.
#   make vivado        from the lab folder. Prints one line for each of the four builds.
#
# Out of context: no pins, no neighbours and an empty chip, so these numbers are the best case.
# In a full design the same block gets less room and longer wires.

set part [expr {[info exists ::env(PART)] ? $::env(PART) : "xczu48dr-ffvg1517-2-e"}]
set lines {}
foreach src {rtl solution} {
  foreach mhz {307.2 491.52} {
    create_project -in_memory -part $part
    read_verilog ../$src/level_trigger.v
    set xdc [open clock.xdc w]
    puts $xdc "create_clock -name aclk -period [format %.3f [expr {1000.0 / $mhz}]] \[get_ports aclk\]"
    close $xdc
    read_xdc clock.xdc
    synth_design -top level_trigger -mode out_of_context
    opt_design
    place_design
    phys_opt_design
    route_design
    set tag ${src}_[string map {. p} $mhz]
    report_timing_summary -file $tag.timing.txt
    report_design_analysis -logic_level_distribution -file $tag.levels.txt
    set path [get_timing_paths -setup -max_paths 1]
    lappend lines [format "%-9s %7.2f MHz   WNS %7.3f ns   %2d logic levels   logic %.3f ns, wires %.3f ns" \
      $src $mhz [get_property SLACK $path] [get_property LOGIC_LEVELS $path] \
      [get_property DATAPATH_LOGIC_DELAY $path] [get_property DATAPATH_NET_DELAY $path]]
    close_project
  }
}
puts "\n[join $lines \n]"
