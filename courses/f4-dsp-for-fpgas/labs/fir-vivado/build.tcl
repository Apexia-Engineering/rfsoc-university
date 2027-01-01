# SPDX-FileCopyrightText: 2026 Apexia LLC
# SPDX-License-Identifier: MIT
#
# F4 module 3: synthesize, place and route each FIR structure on its own
# ("out of context", so no pins are needed), then print one line per structure.
# Reports land in build/<structure>/.

set here   [file dirname [file normalize [info script]]]
set fir    [file join [file dirname $here] fir]
set part   [expr {[info exists ::env(PART)] ? $::env(PART) : "xczu48dr-ffvg1517-1-e"}]
set period [expr {[info exists ::env(PERIOD_NS)] ? $::env(PERIOD_NS) : 1.9}]
set hdl    [expr {[info exists ::env(HDL)] ? $::env(HDL) : "verilog"}]
set sym    [expr {[info exists ::env(SYM)] ? $::env(SYM) : "solution"}]

if {$hdl eq "vhdl"} {
  set files [list $fir/rtl/fir_pkg.vhd $fir/rtl/fir_direct.vhd $fir/rtl/fir_transposed.vhd \
                  $fir/rtl/fir_systolic.vhd $fir/$sym/fir_symmetric.vhd]
  read_vhdl -vhdl2008 $files
} else {
  set files [list $fir/rtl/fir_pkg.sv $fir/rtl/fir_direct.sv $fir/rtl/fir_transposed.sv \
                  $fir/rtl/fir_systolic.sv $fir/$sym/fir_symmetric.sv]
  read_verilog -sv $files
}

set fd [open clock.xdc w]
puts $fd "create_clock -name clk -period $period \[get_ports clk\]"
close $fd
read_xdc -mode out_of_context clock.xdc

proc cells {pattern} {
  return [llength [get_cells -hierarchical -quiet -filter "IS_PRIMITIVE && REF_NAME =~ $pattern"]]
}

set rows [list [format "%-16s %5s %6s %6s %5s %8s %9s" structure DSPs LUTs FFs SRLs "WNS ns" "MHz"]]
foreach top {fir_direct fir_transposed fir_systolic fir_symmetric} {
  file mkdir $top
  synth_design -top $top -part $part -mode out_of_context
  opt_design
  place_design
  phys_opt_design
  route_design
  report_utilization    -file $top/utilization.txt
  report_timing_summary -file $top/timing.txt
  set wns [get_property SLACK [get_timing_paths -setup -max_paths 1 -nworst 1]]
  lappend rows [format "%-16s %5d %6d %6d %5d %8.3f %9.1f" $top \
    [cells DSP48E2] [cells LUT*] [cells FD*] [cells SRL*] $wns [expr {1000.0 / ($period - $wns)}]]
  close_design
}

set fd [open summary.txt w]
foreach row $rows { puts $row; puts $fd $row }
close $fd
puts "fir-vivado: part $part, clock $period ns. The MHz column is an estimate from one run, not a guarantee."
