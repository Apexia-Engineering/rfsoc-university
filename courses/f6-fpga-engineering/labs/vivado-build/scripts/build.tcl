# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# F6: build peak_meter with Vivado's non-project flow, and judge every stage.
# The stages and the checks are the ones flow.py makes on free tools (module 1).
#
#   make test                                    VHDL, for a part the no-cost license covers
#   make test HDL=sv                             SystemVerilog
#   make test PART=xczu48dr-ffvg1517-2-e         the RFSoC 4x2 (needs a license that covers it)

set here  [file dirname [file normalize [info script]]]
set lab   [file dirname $here]
set flow  [file join [file dirname $lab] flow]
set part  [expr {[info exists ::env(PART)] ? $::env(PART) : "xczu1cg-sbva484-1-e"}]
set hdl   [expr {[info exists ::env(HDL)] ? $::env(HDL) : "vhdl"}]
set xdc   [expr {[info exists ::env(XDC)] ? $::env(XDC) : "$flow/constraints/peak_meter.xdc"}]
set top   peak_meter

proc stop {stage why} {
  puts "\nSTOP at $stage: $why"
  exit 1
}

# The worst setup slack as a number, or "none" when no path has a requirement.
proc wns {} {
  set path [get_timing_paths -quiet -setup -max_paths 1 -nworst 1]
  if {[llength $path] == 0} { return none }
  set slack [get_property SLACK $path]
  return [expr {[string is double -strict $slack] ? $slack : "none"}]
}

proc report_stage {name} {
  puts [format "%-12s WNS %s ns, %s critical warnings so far" $name [wns] \
    [get_msg_config -count -severity {CRITICAL WARNING}]]
}

# 1. Read.
if {$hdl eq "sv"} {
  read_verilog -sv $flow/rtl/$top.sv
} else {
  read_vhdl -vhdl2008 $flow/rtl/$top.vhd
}
read_xdc $xdc

# 2. Synthesize. Out of context, because this block has no pins of its own yet.
synth_design -top $top -part $part -mode out_of_context
write_checkpoint -force post_synth.dcp
report_utilization -file utilization_synth.txt
report_stage synthesis

set latches [all_registers -quiet -level_sensitive]
if {[llength $latches] > 0} { stop synthesis "[llength $latches] latches: $latches" }

# 3. Is every register on a clock you defined?
set lost {}
foreach pin [all_registers -quiet -clock_pins] {
  if {[llength [get_clocks -quiet -of_objects $pin]] == 0} { lappend lost $pin }
}
if {[llength $lost] > 0} { stop constraints "[llength $lost] register clock pins have no clock" }

# 4. Implement, looking at the slack after each step.
opt_design
report_stage opt
place_design
report_stage place
phys_opt_design
report_stage phys_opt
route_design
report_stage route
write_checkpoint -force post_route.dcp

# 5. Report.
report_methodology    -file methodology.txt
report_timing_summary -delay_type min_max -max_paths 10 -file timing.txt
report_utilization    -file utilization.txt
report_drc            -file drc.txt

# 6. Judge. WNS alone is not enough: hold and pulse width are failures too.
set setup [wns]
set hold  [get_property SLACK [get_timing_paths -hold -max_paths 1 -nworst 1]]
set crit  [get_msg_config -count -severity {CRITICAL WARNING}]
# This sentence also covers pulse width, which is in neither of the two slacks (module 16).
set met   [string match "*All user specified timing constraints are met.*" \
  [report_timing_summary -no_detailed_paths -return_string]]
puts "\n$top on $part: WNS $setup ns, WHS $hold ns, $crit critical warnings"
if {$setup eq "none"} { stop timing "no path has a requirement" }
if {$setup < 0}       { stop timing "setup fails, see timing.txt" }
if {$hold < 0}        { stop timing "hold fails, see timing.txt" }
if {!$met}            { stop timing "setup and hold pass and the constraints are still not met: read the pulse width table in timing.txt" }
if {$crit > 0}        { stop messages "read every critical warning in vivado.log" }
puts "GOOD: every stage passed"
